#include <Arduino.h>
const byte CHAN_SPAD = 2;

volatile uint32_t tong_xung = 0;
volatile bool dang_do = false;

void dem_xung() {
  if (dang_do) tong_xung++;
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(100);

  pinMode(CHAN_SPAD, INPUT);

  attachInterrupt(
    digitalPinToInterrupt(CHAN_SPAD),
    dem_xung,
    RISING
  );

  Serial.println("# READY");
}

void loop() {
  if (!Serial.available()) return;

  long giay = Serial.parseInt();

  while (Serial.available())
    Serial.read();

  if (giay <= 0 || giay > 300) {
    Serial.println("ERROR invalid_seconds");
    return;
  }

  uint32_t thoi_gian_can_do =
      (uint32_t)giay * 1000000UL;

  noInterrupts();
  tong_xung = 0;
  uint32_t bat_dau = micros();
  dang_do = true;
  interrupts();

  while ((uint32_t)(micros() - bat_dau)
         < thoi_gian_can_do) {
  }

  noInterrupts();
  dang_do = false;
  uint32_t ket_thuc = micros();
  uint32_t ket_qua = tong_xung;
  interrupts();

  float thoi_gian_s =
      (uint32_t)(ket_thuc - bat_dau) / 1000000.0f;

  float toc_do = ket_qua / thoi_gian_s;

  Serial.print("Thoi gian: ");
  Serial.println(thoi_gian_s, 6);

  Serial.print("Tong xung ");
  Serial.println(ket_qua);

 Serial.print("Toc do: ");
Serial.print(toc_do, 2);
Serial.println(" xung/s");

  Serial.println("END");
}
