// Uniquement GET : aucune API de changement de mode ou de mouvement enregistrée.
#include <unitree/robot/client/client.hpp>
#include <unitree/robot/channel/channel_factory.hpp>
#include <chrono>
#include <iostream>
#include <thread>

class ReadSport : public unitree::robot::Client {
 public:
  ReadSport() : Client("sport", false) {}
  void Init() { SetApiVersion("1.0.0.0"); RegistApi(7001); RegistApi(7002); }
  void Read(int id) {
    if (id != 7001 && id != 7002) return;
    std::string data;
    int code = Call(id, "", data);
    std::cout << "sport GET " << id << " code=" << code << " data=" << data << std::endl;
  }
};
class ReadSwitcher : public unitree::robot::Client {
 public:
  ReadSwitcher() : Client("motion_switcher", false) {}
  void Init() { SetApiVersion("1.0.0.1"); RegistApi(1001); }
  void Read() {
    std::string data;
    int code = Call(1001, "", data);
    std::cout << "motion_switcher CheckMode code=" << code << " data=" << data << std::endl;
  }
};
int main() {
  unitree::robot::ChannelFactory::Instance()->Init(0, "eth0");
  ReadSport sport; sport.Init(); sport.SetTimeout(3.0f);
  ReadSwitcher switcher; switcher.Init(); switcher.SetTimeout(3.0f);
  std::this_thread::sleep_for(std::chrono::seconds(1));
  sport.Read(7001); sport.Read(7002); switcher.Read();
}
