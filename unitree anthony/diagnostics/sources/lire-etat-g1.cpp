// Diagnostic PASSIF : abonnement LowState uniquement, aucun LowCmd/publisher/client moteur.
#include <unitree/robot/channel/channel_subscriber.hpp>
#include <unitree/idl/hg/LowState_.hpp>
#include <chrono>
#include <iostream>
#include <mutex>
#include <thread>

int main(int argc, char** argv) {
  unitree::robot::ChannelFactory::Instance()->Init(0, argc > 1 ? argv[1] : "eth0");
  std::mutex lock;
  unitree_hg::msg::dds_::LowState_ last;
  unsigned count = 0;
  uint32_t first_tick = 0;
  auto latest = std::chrono::steady_clock::now();
  unitree::robot::ChannelSubscriber<unitree_hg::msg::dds_::LowState_> sub("rt/lowstate");
  sub.InitChannel([&](const void* p) {
    std::lock_guard<std::mutex> guard(lock);
    last = *static_cast<const unitree_hg::msg::dds_::LowState_*>(p);
    if (!count) first_tick = last.tick();
    ++count;
    latest = std::chrono::steady_clock::now();
  }, 1);
  std::this_thread::sleep_for(std::chrono::seconds(8));
  {
    std::lock_guard<std::mutex> guard(lock);
    std::cout << "{\"samples\":" << count;
    if (count) {
      auto age = std::chrono::duration_cast<std::chrono::milliseconds>(
          std::chrono::steady_clock::now() - latest).count();
      std::cout << ",\"first_tick\":" << first_tick << ",\"last_tick\":" << last.tick()
                << ",\"age_ms\":" << age << ",\"mode_machine\":" << unsigned(last.mode_machine())
                << ",\"reserve\":[";
      for (size_t i = 0; i < last.reserve().size(); ++i)
        std::cout << (i ? "," : "") << last.reserve()[i];
      std::cout << "],\"motors\":[";
      for (size_t i = 0; i < last.motor_state().size(); ++i) {
        const auto& m = last.motor_state()[i];
        std::cout << (i ? "," : "") << "{\"index\":" << i << ",\"mode\":" << unsigned(m.mode())
                  << ",\"status\":" << m.motorstate() << ",\"voltage\":" << m.vol()
                  << ",\"temperature\":[" << m.temperature()[0] << "," << m.temperature()[1] << "]}";
      }
      std::cout << "]";
    }
    std::cout << "}\n";
  }
  sub.CloseChannel();
  return count ? 0 : 2;
}
