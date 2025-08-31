#include <Arduino.h>
#include <IRrecv.h>
#include <IRremoteESP8266.h>
#include <IRutils.h>
#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>

/**
 * This script is developed by: Gustavo Henn - https://github.com/ELColette223/
 * 
 * Please feel free to use and modify this code for your own projects.
 * If you find this code useful, consider giving credit or contributing back to the community.
 * 
 * v1.0 - Initial version
 */

const uint16_t RECV_PIN = 5;  // D4 NodeMCU/ESP8266
IRrecv irrecv(RECV_PIN);
decode_results results;

// WiFi config
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// Webhook config
const char* webhook_host = "0.0.0.0"; // PC IP address
const uint16_t webhook_port = 5000; // Python server port
const char* webhook_path = "/ir"; // Path to endpoint


void setup() {
  Serial.begin(115200);
  irrecv.enableIRIn();  // Start receiving IR signals

  // WiFi connection
  WiFi.begin(ssid, password);
  Serial.print("WiFi Connecting...");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi Connected!");
  Serial.print("IP: ");
  Serial.println(WiFi.localIP());
}

void loop() {
  if (irrecv.decode(&results)) {

    // Formato detalhado compatível
    String msg = "0x" + String((uint32_t)results.value, HEX);
    msg.toUpperCase();
    msg += ", " + String(typeToString(results.decode_type));
    msg += ", Address: 0x" + String(results.address, HEX);
    msg += ", Command: 0x" + String(results.command, HEX);

    Serial.println(msg);

    // Envia via HTTP POST
    if (WiFi.status() == WL_CONNECTED) {
      HTTPClient http;
      WiFiClient client;
      String url = String("http://") + webhook_host + ":" + String(webhook_port) + webhook_path;
      http.begin(client, url);
      http.addHeader("Content-Type", "application/json");
      String payload = String("{\"ir_signal\": \"") + msg + "\"}";
      int httpCode = http.POST(payload);
      Serial.print("HTTP POST: ");
      Serial.println(httpCode);
      http.end();
    } else {
      Serial.println("WiFi not connected, cannot send data.");
    }

    irrecv.resume();
  }
}
