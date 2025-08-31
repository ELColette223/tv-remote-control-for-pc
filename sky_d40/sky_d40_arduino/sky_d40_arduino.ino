#include <IRremote.h>

/**
 * This script is developed by: Gustavo Henn - https://github.com/ELColette223/
 * 
 * Please feel free to use and modify this code for your own projects.
 * If you find this code useful, consider giving credit or contributing back to the community.
 * 
 * v1.0 - Initial version
 */

// Change this pin number to the one you are using
const int RECV_PIN = 2;

typedef struct {
  uint32_t code;
  const char* name;
} IRCode;

void setup() {
  Serial.begin(115200);
  IrReceiver.begin(RECV_PIN, ENABLE_LED_FEEDBACK);
}

void loop() {
  if (IrReceiver.decode()) {
    uint32_t code = IrReceiver.decodedIRData.decodedRawData;
    
    Serial.print("0x");
    Serial.print(code, HEX);
    
    // Mostra informações extras da biblioteca
    Serial.print(getProtocolString(IrReceiver.decodedIRData.protocol));
    Serial.print(", Address: 0x");
    Serial.print(IrReceiver.decodedIRData.address, HEX);
    Serial.print(", Command: 0x");
    Serial.println(IrReceiver.decodedIRData.command, HEX);
    
    IrReceiver.resume();  // Pronto para próxima leitura
  }
}
