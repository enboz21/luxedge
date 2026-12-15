"""GNOME Wayland monitor capture through the user's XDG ScreenCast session."""
import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field

import gi
from gi.repository import Gio, GLib

gi.require_version('Gst', '1.0')
gi.require_version('GstVideo', '1.0')
from gi.repository import Gst, GstVideo

from frame_processing import CaptureUnavailable

PORTAL = 'org.freedesktop.portal.Desktop'
PORTAL_PATH = '/org/freedesktop/portal/desktop'
SCREENCAST = 'org.freedesktop.portal.ScreenCast'
REQUEST = 'org.freedesktop.portal.Request'
SESSION = 'org.freedesktop.portal.Session'
DISPLAY_CONFIG = 'org.gnome.Mutter.DisplayConfig'
DISPLAY_PATH = '/org/gnome/Mutter/DisplayConfig'


class CaptureCancelled(Exception):
    pass


@dataclass(frozen=True)
class Screenshot:
    width: int
    height: int
    raw: bytes
    # PipeWire returns this same immutable sample until a new one arrives.
    edge_packets: dict = field(default_factory=dict, compare=False, repr=False, init=False)


def screenshot_from_sample(sample):
    info = GstVideo.VideoInfo.new_from_caps(sample.get_caps())
    buffer = sample.get_buffer()
    meta = GstVideo.buffer_get_video_meta(buffer)
    offset = meta.offset[0] if meta else info.offset[0]
    stride = meta.stride[0] if meta else info.stride[0]
    row_bytes = info.width * 4
    mapped, mapping = buffer.map(Gst.MapFlags.READ)
    if not mapped:
        raise CaptureUnavailable('PipeWire karesi okunamadı.')
    try:
        data = memoryview(mapping.data)
        if offset < 0 or stride < row_bytes or offset + (info.height - 1) * stride + row_bytes > len(data):
            raise CaptureUnavailable('PipeWire karesinin boyutu geçersiz.')
        if stride == row_bytes:
            raw = bytes(data[offset:offset + row_bytes * info.height])
        else:
            raw = b''.join(data[start:start + row_bytes]
                           for start in range(offset, offset + stride * info.height, stride))
        return Screenshot(info.width, info.height, raw)
    finally:
        buffer.unmap(mapping)


class ScreenCastRequest:
    def __init__(self, bus, context, cancellable):
        self.bus = bus
        self.context = context
        self.cancellable = cancellable

    def call(self, method, signature, args=(), options=None, timeout=10):
        token = 'luxedge_' + uuid.uuid4().hex
        sender = self.bus.get_unique_name()[1:].replace('.', '_')
        path = f'{PORTAL_PATH}/request/{sender}/{token}'
        values = {'handle_token': GLib.Variant('s', token), **(options or {})}
        response = []
        subscription = self.bus.signal_subscribe(
            PORTAL, REQUEST, 'Response', path, None, Gio.DBusSignalFlags.NONE,
            lambda _bus, _sender, _path, _iface, _signal, params: response.append(params.unpack()),
        )
        try:
            actual_path, = self.bus.call_sync(
                PORTAL, PORTAL_PATH, SCREENCAST, method, GLib.Variant(signature, (*args, values)),
                GLib.VariantType.new('(o)'), Gio.DBusCallFlags.NONE, 5000, self.cancellable,
            ).unpack()
            if actual_path != path:
                path = actual_path
                raise CaptureUnavailable('Ekran paylaşımı portalı istek adresini doğrulayamadı.')
            deadline = time.monotonic() + timeout
            while not response and not self.cancellable.is_cancelled() and time.monotonic() < deadline:
                while self.context.pending():
                    self.context.iteration(False)
                if not response:
                    time.sleep(0.025)
            if self.cancellable.is_cancelled():
                raise CaptureCancelled()
            if not response:
                raise CaptureUnavailable('Ekran paylaşımı penceresi zaman aşımına uğradı.')
            code, result = response[0]
            if code == 1:
                raise CaptureCancelled()
            if code != 0:
                raise CaptureUnavailable('GNOME ekran paylaşımı isteğini tamamlayamadı.')
            return result
        finally:
            self.bus.signal_unsubscribe(subscription)
            if not response:
                self.bus.call(PORTAL, path, REQUEST, 'Close', None, None,
                              Gio.DBusCallFlags.NONE, 1000, None, None)

    def remote_fd(self, session):
        result, fd_list = self.bus.call_with_unix_fd_list_sync(
            PORTAL, PORTAL_PATH, SCREENCAST, 'OpenPipeWireRemote', GLib.Variant('(oa{sv})', (session, {})),
            GLib.VariantType.new('(h)'), Gio.DBusCallFlags.NONE, 5000, None, self.cancellable,
        )
        return fd_list.get(result.unpack()[0])


class PipeWireMonitor:
    def __init__(self, remote_fd, node, serial):
        self.pipeline = None
        self.last_frame = None
        self.first_frame_deadline = time.monotonic() + 8
        try:
            self.pipeline = Gst.parse_launch(
                'pipewiresrc name=source client-name=LuxEdge on-disconnect=eos ! '
                'videoconvert ! video/x-raw,format=BGRA ! '
                'appsink name=frames max-buffers=1 drop=true sync=false enable-last-sample=false'
            )
            source = self.pipeline.get_by_name('source')
            source.set_property('fd', remote_fd)
            if serial is None:
                source.set_property('path', str(node))
            else:
                source.set_property('target-object', str(serial))
            self.sink = self.pipeline.get_by_name('frames')
            self.bus = self.pipeline.get_bus()
            if self.pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
                raise CaptureUnavailable('PipeWire ekran akışı başlatılamadı.')
        except Exception:
            self.close()
            raise

    def check(self):
        message = self.bus.pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
        if message and message.type == Gst.MessageType.ERROR:
            error, _ = message.parse_error()
            raise CaptureUnavailable(error.message)
        if message:
            raise CaptureUnavailable('PipeWire ekran akışı sona erdi.')
        if self.last_frame is None:
            self.grab()
            if self.last_frame is None and time.monotonic() >= self.first_frame_deadline:
                raise CaptureUnavailable('PipeWire ekrandan ilk kareyi alamadı.')

    def grab(self):
        sample = self.sink.emit('try-pull-sample', 0)
        if sample is not None:
            self.last_frame = screenshot_from_sample(sample)
        return self.last_frame

    def close(self):
        if self.pipeline is not None:
            self.pipeline.set_state(Gst.State.NULL)


class WaylandCapture:
    def __init__(self, slots_path, monitors_changed, log):
        self.slots_path = slots_path
        self.restore_path = slots_path.with_name('wayland-restore.json')
        self.monitors_changed = monitors_changed
        self.log = log
        self.lock = threading.Lock()
        self.layout_lock = threading.Lock()
        self.state = 'idle'
        self.message = ''
        self.sources = {}
        self.descriptors = {}
        self.thread = None
        self.cancel = None
        self.closing = False
        self.standby = False
        self.pending_start = False
        self.standby_after = 0
        self.fullscreen_at = 0
        self.fullscreen = None
        self.fullscreen_layout = {}
        self.fullscreen_layout_at = 0
        self.accent_checked_at = -1
        self.accent_color = None
        schema = Gio.SettingsSchemaSource.get_default().lookup('org.gnome.desktop.interface', True)
        self.appearance = Gio.Settings.new_full(schema, None, None) if schema and schema.has_key('accent-color') else None

    @property
    def monitors(self):
        with self.lock:
            return dict(self.descriptors)

    def snapshot(self):
        with self.lock:
            message = self.message
            if self.standby and self.fullscreen is None:
                message = 'Bekleme rengi etkin. Ekran yakalamak için GNOME tam ekran algılamasını etkinleştir.'
            return {'state': self.state, 'message': message, 'monitors': sorted(self.descriptors),
                    'fullscreen_available': self.fullscreen is not None}

    def start(self, *, reselect=False):
        with self.lock:
            if self.closing:
                return False
            if self.standby:
                self.pending_start = True
                return True
            if self.thread is not None:
                return False
            self._start_locked(reselect)
            return True

    def _start_locked(self, reselect=False):
        self.pending_start = False
        self.state = 'requesting'
        self.message = 'GNOME penceresinden LuxEdge ile paylaşılacak ekranları seçin.'
        self.cancel = Gio.Cancellable.new()
        self.thread = threading.Thread(target=self._run, args=(reselect,), name='wayland-capture', daemon=True)
        self.thread.start()

    def set_standby(self, standby):
        with self.lock:
            if self.standby == standby or self.closing:
                return
            # The system chooser can temporarily cover the fullscreen window.
            if standby and (self.state == 'requesting' or time.monotonic() < self.standby_after):
                return
            self.standby = standby
            if standby:
                if self.thread is not None:
                    self.pending_start = True
                    self.cancel.cancel()
                self.state = 'standby'
                self.message = 'Bekleme rengi etkin. Tam ekranda ekran yakalama başlayacak.'
            elif self.thread is None:
                if self.pending_start:
                    self._start_locked()
                else:
                    self.state, self.message = 'idle', 'Ekran paylaşımını başlatabilirsiniz.'

    def fullscreen_monitors(self):
        now = time.monotonic()
        if now < self.fullscreen_at + 0.25:
            return self.fullscreen
        self.fullscreen_at = now
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            monitors, = bus.call_sync(
                'org.gnome.Shell', '/com/luxedge/Fullscreen', 'com.luxedge.Fullscreen',
                'GetState', None, GLib.VariantType.new('(a(iib))'), Gio.DBusCallFlags.NO_AUTO_START, 400, None,
            ).unpack()
            positions = {(x, y) for x, y, _ in monitors}
            if self.fullscreen_layout.keys() != positions or now >= self.fullscreen_layout_at + 2:
                self.fullscreen_layout = self._monitor_layout(bus)
                self.fullscreen_layout_at = now
            self.fullscreen = {self.fullscreen_layout[x, y][0] for x, y, active in monitors
                               if active and (x, y) in self.fullscreen_layout}
        except (GLib.Error, ValueError, OSError):
            self.fullscreen = None
            self.fullscreen_at = now + 0.75
        return self.fullscreen

    def system_accent_color(self):
        now = time.monotonic()
        if now < self.accent_checked_at + 1:
            return self.accent_color
        self.accent_checked_at = now
        if self.appearance is not None:
            try:
                gi.require_version('Adw', '1')
                from gi.repository import Adw
                accent = getattr(Adw.AccentColor, self.appearance.get_string('accent-color').upper())
                rgba = accent.to_rgba()
                self.accent_color = '#{:02x}{:02x}{:02x}'.format(
                    round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255))
            except (AttributeError, ValueError):
                self.accent_color = None
        return self.accent_color

    def close(self):
        with self.lock:
            self.closing = True
            thread = self.thread
            if self.cancel is not None:
                self.cancel.cancel()
        if thread is not None:
            thread.join(timeout=3)

    def grab(self, monitor):
        with self.lock:
            index = monitor['index']
            if self.descriptors.get(index) is not monitor:
                raise CaptureUnavailable(f'Monitör {index} paylaşılmıyor.')
            frame = self.sources[index].grab()
            if frame is None:
                raise CaptureUnavailable(f'Monitör {index} henüz kare göndermedi.')
            return frame

    def _monitor_layout(self, bus):
        with self.layout_lock:
            return self._read_monitor_layout(bus)

    def _read_monitor_layout(self, bus):
        _, physical, logical, _ = bus.call_sync(
            DISPLAY_CONFIG, DISPLAY_PATH, DISPLAY_CONFIG, 'GetCurrentState', None, None,
            Gio.DBusCallFlags.NONE, 1000, None,
        ).unpack()
        names = {tuple(spec): props.get('display-name', spec[0]) for spec, _, props in physical}
        try:
            slots = json.loads(self.slots_path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            slots = []
        if not isinstance(slots, list) or any(not isinstance(slot, str) for slot in slots):
            raise CaptureUnavailable('Kayıtlı GNOME monitör listesi okunamadı.')
        result = {}
        updated = list(slots)
        for x, y, _scale, _transform, primary, specs, _props in sorted(logical, key=lambda m: (not m[4], m[0], m[1])):
            spec = tuple(min(specs))
            key = json.dumps(spec, ensure_ascii=False)
            if key not in updated:
                updated.append(key)
            result[x, y] = (updated.index(key) + 1, names.get(spec, spec[0]), primary)
        if slots != updated:
            temporary = self.slots_path.with_suffix('.tmp')
            temporary.write_text(json.dumps(updated, ensure_ascii=False), encoding='utf-8')
            temporary.replace(self.slots_path)
        return result

    def _portal_options(self, bus, reselect):
        options = {'types': GLib.Variant('u', 1), 'multiple': GLib.Variant('b', True)}
        version, = bus.call_sync(
            PORTAL, PORTAL_PATH, 'org.freedesktop.DBus.Properties', 'Get',
            GLib.Variant('(ss)', (SCREENCAST, 'version')), None, Gio.DBusCallFlags.NONE, 3000, self.cancel,
        ).unpack()
        if version >= 4:
            options['persist_mode'] = GLib.Variant('u', 2)
        if version >= 4 and not reselect:
            try:
                token = json.loads(self.restore_path.read_text(encoding='utf-8'))
                if isinstance(token, str) and token:
                    options['restore_token'] = GLib.Variant('s', token)
            except (OSError, ValueError):
                pass
        return options

    def _save_restore_token(self, token):
        if not token:
            self.restore_path.unlink(missing_ok=True)
            return
        temporary = self.restore_path.with_suffix('.tmp')
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as output:
            json.dump(token, output)
        temporary.replace(self.restore_path)

    def _run(self, reselect):
        context = GLib.MainContext.new()
        context.push_thread_default()
        bus = None
        session = None
        remote_fd = None
        subscriptions = []
        sources = {}
        ended = threading.Event()
        state, message = 'stopped', 'Ekran paylaşımı durdu. Tekrar başlatabilirsiniz.'
        try:
            if not os.environ.get('WAYLAND_DISPLAY'):
                raise CaptureUnavailable('LuxEdge ekran yakalama için bir GNOME Wayland oturumu gerektiriyor.')
            Gst.init(None)
            address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, self.cancel)
            bus = Gio.DBusConnection.new_for_address_sync(
                address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None, self.cancel,
            )
            if Gio.DesktopAppInfo.new('com.luxedge.app.desktop'):
                try:
                    bus.call_sync(PORTAL, PORTAL_PATH, 'org.freedesktop.host.portal.Registry', 'Register',
                                  GLib.Variant('(sa{sv})', ('com.luxedge.app', {})), None,
                                  Gio.DBusCallFlags.NONE, 3000, self.cancel)
                except GLib.Error as error:
                    self.log.warning('[WAYLAND] Portal uygulama kimliği kaydedilemedi: %s', error.message)
            portal = ScreenCastRequest(bus, context, self.cancel)
            subscriptions.append(bus.signal_subscribe(
                DISPLAY_CONFIG, DISPLAY_CONFIG, 'MonitorsChanged', DISPLAY_PATH, None, Gio.DBusSignalFlags.NONE,
                lambda *_: ended.set(),
            ))
            layout = self._monitor_layout(bus)
            session = portal.call('CreateSession', '(a{sv})', options={
                'session_handle_token': GLib.Variant('s', 'luxedge_' + uuid.uuid4().hex),
            })['session_handle']
            subscriptions.append(bus.signal_subscribe(
                PORTAL, SESSION, 'Closed', session, None, Gio.DBusSignalFlags.NONE, lambda *_: ended.set(),
            ))
            portal.call('SelectSources', '(oa{sv})', (session,), self._portal_options(bus, reselect))
            approved = portal.call('Start', '(osa{sv})', (session, ''), timeout=120)
            try:
                self._save_restore_token(approved.get('restore_token'))
            except OSError as error:
                self.log.warning('[WAYLAND] Ekran paylaşımı izni kaydedilemedi: %s', error)
            if not approved['streams']:
                raise CaptureCancelled()
            remote_fd = portal.remote_fd(session)
            descriptors = {}
            for node, properties in approved['streams']:
                position = tuple(properties.get('position', ()))
                if properties.get('source_type', 1) != 1 or position not in layout:
                    raise CaptureUnavailable('Paylaşılan ekran GNOME monitörleriyle eşleştirilemedi.')
                index, name, primary = layout[position]
                if index in sources:
                    raise CaptureUnavailable('Aynı monitör için birden fazla paylaşım akışı açıldı.')
                width, height = properties.get('size', (0, 0))
                descriptors[index] = {'index': index, 'name': name, 'left': position[0], 'top': position[1],
                                      'width': width, 'height': height, 'is_primary': primary}
                sources[index] = PipeWireMonitor(remote_fd, node, properties.get('pipewire-serial'))

            while not self.cancel.is_cancelled():
                while context.pending():
                    context.iteration(False)
                if ended.is_set():
                    break
                with self.lock:
                    if self.standby or self.closing:
                        break
                    for stream in sources.values():
                        stream.check()
                    if not self.descriptors and all(stream.last_frame is not None for stream in sources.values()):
                        for index, stream in sources.items():
                            descriptors[index].update(width=stream.last_frame.width, height=stream.last_frame.height)
                        self.sources = sources
                        self.descriptors = descriptors
                        self.state = 'active'
                        self.message = 'Ekran paylaşımı etkin.'
                        self.standby_after = time.monotonic() + 0.5
                        self.monitors_changed(list(descriptors.values()))
                time.sleep(0.05)
        except CaptureCancelled:
            state, message = 'cancelled', 'Ekran paylaşımı iptal edildi. Tekrar başlatabilirsiniz.'
        except Exception as error:
            if not self.cancel.is_cancelled() and not ended.is_set():
                state, message = 'error', f'Ekran paylaşımı başlatılamadı veya kesildi: {error}'
                self.log.warning('[WAYLAND] %s', message)
        finally:
            with self.lock:
                self.sources = {}
                if self.descriptors:
                    self.descriptors = {}
                    if not self.standby:
                        self.monitors_changed([])
            try:
                for stream in sources.values():
                    stream.close()
            finally:
                if remote_fd is not None:
                    os.close(remote_fd)
                if bus is not None:
                    for subscription in subscriptions:
                        bus.signal_unsubscribe(subscription)
                    if session is not None:
                        bus.call(PORTAL, session, SESSION, 'Close', None, None,
                                 Gio.DBusCallFlags.NONE, 1000, None, None)
                    try:
                        bus.flush_sync(None)
                        bus.close_sync(None)
                    except GLib.Error:
                        pass
                context.pop_thread_default()
                with self.lock:
                    self.thread = None
                    if not self.standby:
                        if self.pending_start and not self.closing:
                            self._start_locked()
                        else:
                            self.state, self.message = state, message
