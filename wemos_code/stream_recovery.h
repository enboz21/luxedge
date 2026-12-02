#pragma once
#include <stdint.h>

enum class StreamRecovery : uint8_t { Wait, RebindUdp, ReconnectWifi, Restart };

inline StreamRecovery nextStreamRecovery(StreamRecovery stage, uint32_t ledAge,
                                         uint32_t udpAge, uint32_t networkAge, uint32_t stageAge) {
  if (stage == StreamRecovery::Wait && ledAge >= 5000 && udpAge >= 5000) {
    return StreamRecovery::RebindUdp;
  }
  if (stage == StreamRecovery::RebindUdp && ledAge >= 20000 &&
      networkAge >= 20000 && stageAge >= 15000) {
    return StreamRecovery::ReconnectWifi;
  }
  if (stage == StreamRecovery::ReconnectWifi && ledAge >= 60000 &&
      networkAge >= 60000 && stageAge >= 40000) {
    return StreamRecovery::Restart;
  }
  return StreamRecovery::Wait;
}
