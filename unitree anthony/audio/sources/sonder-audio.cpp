#include <iostream>
#include <chrono>
#include <thread>
#include <unitree/robot/channel/channel_factory.hpp>
#include <unitree/robot/client/client.hpp>

// Ce diagnostic ne possède aucune API de mouvement ni de modification du volume.
class AudioProbe : public unitree::robot::Client {
 public:
  AudioProbe() : Client("voice", false) {}
  void Init() {
    SetApiVersion("1.0.0.0");
    RegistApi(1005);  // API Unitree G1 : lecture du volume seulement.
  }
  int GetVolume(std::string& data) { return Call(1005, "", data); }
};

int main(int argc, char** argv) {
  unitree::robot::ChannelFactory::Instance()->Init(0, argc > 1 ? argv[1] : "eth0");
  AudioProbe audio;
  audio.Init();
  audio.SetTimeout(3.0f);
  std::this_thread::sleep_for(std::chrono::seconds(1));
  std::string data;
  const int result = audio.GetVolume(data);
  std::cout << "GetVolume: code=" << result << " data=" << data << std::endl;
  return result == 0 ? 0 : 2;
}
