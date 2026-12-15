#pragma once
#include <stdint.h>
#include <string.h>

// A complete LX1 datagram describes one frame. Never depend on earlier UDP
// packets and never touch the strips until the whole input has been checked.
inline uint16_t decodeLX1(const uint8_t* packet, uint16_t size, uint8_t* rgb, uint16_t capacity) {
  if (size < 5 || size % 3 == 0 || packet[0] != (size == 5 ? 0xF0 : 0xF1)) return 0;
  const uint16_t count = packet[1];
  if (!count || count > capacity || size >= count * 3) return 0;
  memcpy(rgb, packet + 2, 3);
  if (size == 5) {
    for (uint16_t i = 1; i < count; ++i) memcpy(rgb + 3 * i, rgb, 3);
    return count;
  }

  uint16_t pos = 5;
  uint16_t written = 1;
  while (written < count) {
    if (pos >= size) return 0;
    const uint8_t op = packet[pos++];
    uint8_t* next = rgb + written * 3;
    const uint8_t* previous = next - 3;
    if (op < 0x40) {
      next[0] = previous[0] + (op >> 4) - 2;
      next[1] = previous[1] + ((op >> 2) & 3) - 2;
      next[2] = previous[2] + (op & 3) - 2;
      ++written;
    } else if (op >= 0x80 && op < 0xC0) {
      if (pos >= size) return 0;
      const int dg = (op & 63) - 32;
      const uint8_t residual = packet[pos++];
      next[0] = previous[0] + dg + (residual >> 4) - 8;
      next[1] = previous[1] + dg;
      next[2] = previous[2] + dg + (residual & 15) - 8;
      ++written;
    } else {
      const uint16_t run = (op & 63) + 1;
      if (written + run > count) return 0;
      if (op < 0x80) {
        for (uint16_t i = 0; i < run; ++i) memcpy(next + 3 * i, previous, 3);
      } else {
        if (pos + 3 * run > size) return 0;
        memcpy(next, packet + pos, 3 * run);
        pos += 3 * run;
      }
      written += run;
    }
  }
  // One zero byte prevents confusion with legacy, unframed 3*N RGB.
  if (pos % 3 == 0 && pos < size && packet[pos] == 0) ++pos;
  return pos == size ? count : 0;
}
