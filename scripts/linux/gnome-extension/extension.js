import Gio from 'gi://Gio';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const INTERFACE = `
<node>
  <interface name="com.luxedge.Fullscreen">
    <method name="GetState">
      <arg name="monitors" type="a(iib)" direction="out"/>
    </method>
  </interface>
</node>`;

export default class LuxEdgeFullscreen extends Extension {
    enable() {
        this.service = Gio.DBusExportedObject.wrapJSObject(INTERFACE, this);
        this.service.export(Gio.DBus.session, '/com/luxedge/Fullscreen');
    }

    GetState() {
        return Main.layoutManager.monitors.map(({x, y, index}) =>
            [x, y, !Main.sessionMode.isLocked && global.display.get_monitor_in_fullscreen(index)]);
    }

    disable() {
        this.service.unexport();
        this.service = null;
    }
}
