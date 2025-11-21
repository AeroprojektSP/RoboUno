// Program Arduino do sterowania 4 serwami
// Odbiera komendy z Seriala i wykonuje ruchy ramienia.

#include <Servo.h>

// Definicja pinów i obiektów Servo
// Serwa są podłączone do pinów 2, 3, 4, 5
#define NUM_SERVOS 4
Servo servos[NUM_SERVOS];
const int servo_pins[NUM_SERVOS] = {2, 3, 4, 5}; 

// Magazyn ramek (do 10 klatek po 4 kąty)
#define MAX_FRAMES 10
int frame_store[MAX_FRAMES][NUM_SERVOS];
int current_frame_count = 0;

// Ostatnio ustawione pozycje (do inicjalizacji)
int current_positions[NUM_SERVOS] = {90, 90, 90, 90};

void setup() {
  Serial.begin(9600);
  while (!Serial); // Czekaj na połączenie Serial (tylko dla Leonardo/Micro)

  // Inicjalizacja serw
  for (int i = 0; i < NUM_SERVOS; i++) {
    servos[i].attach(servo_pins[i]);
    // Ustawienie początkowe na 90 stopni (środek)
    servos[i].write(current_positions[i]); 
    delay(15);
  }
  
  Serial.println("Robot Arm Ready. Send commands: S, L, F, P.");
}

void loop() {
  // Sprawdzanie, czy są dostępne dane z portu szeregowego
  if (Serial.available() > 0) {
    String command_line = Serial.readStringUntil('\n');
    command_line.trim(); // Usuwamy białe znaki
    
    // Sprawdzamy, czy odebrano coś sensownego
    if (command_line.length() > 0) {
      processCommand(command_line);
    }
  }
}

// Funkcja do parsowania i wykonywania komend
void processCommand(String command_line) {
  // Wydzielenie pierwszej litery (komendy)
  char command_char = command_line.charAt(0);
  
  // Reszta linii to argumenty (kąty, index, itp.)
  String args = command_line.substring(1);
  args.trim();

  Serial.print("Odebrano: ");
  Serial.println(command_line);
  
  switch (command_char) {
    case 'S': // Ustaw Serwo: S [indeks_serwa] [kąt] (np. S 1 90)
      handleSetServo(args);
      break;
      
    case 'L': // Tryb Nauki: L (resetuje liczbę klatek)
      handleLearnMode();
      break;
      
    case 'F': // Zapisz Klatkę: F [kąt1] [kąt2] [kąt3] [kąt4] (np. F 90 45 120 70)
      handleSaveFrame(args);
      break;
      
    case 'P': // Odtwórz: P (odtwarza zarejestrowane klatki 3 razy)
      handlePlayback();
      break;
      
    default:
      Serial.println("Nieznana komenda.");
      break;
  }
}

// --- Obsługa komend ---

// S [index] [angle]
void handleSetServo(String args) {
  // Rozdzielamy argumenty
  int first_space = args.indexOf(' ');
  if (first_space == -1) {
      Serial.println("Blad: S wymaga 2 argumentow.");
      return;
  }

  // Parsowanie indexu i kąta
  int servo_index = args.substring(0, first_space).toInt();
  int angle = args.substring(first_space + 1).toInt();
  
  // Sprawdzanie poprawności danych
  if (servo_index >= 1 && servo_index <= NUM_SERVOS && angle >= 0 && angle <= 180) {
    // Indeksy w tablicy C++ są od 0 do 3, dlatego odejmujemy 1
    int servo_array_index = servo_index - 1; 
    
    // Ustawienie serwa na nową pozycję
    servos[servo_array_index].write(angle);
    current_positions[servo_array_index] = angle;
    Serial.print("Serwo ");
    Serial.print(servo_index);
    Serial.print(" ustawione na ");
    Serial.print(angle);
    Serial.println(" stopni.");
  } else {
    Serial.println("Blad: Niepoprawny index serwa lub kąt (0-180).");
  }
}

// L (Learn)
void handleLearnMode() {
  current_frame_count = 0;
  Serial.println("Tryb nauki wlaczony. Licznik klatek wyzerowany.");
}

// F [angle1] [angle2] [angle3] [angle4]
void handleSaveFrame(String args) {
  if (current_frame_count >= MAX_FRAMES) {
    Serial.println("Blad: Osiagnieto limit klatek (10).");
    return;
  }
  
  // Licznik do parsowania kolejnych kątów
  int servo_idx = 0;
  int last_index = 0;
  int current_index;
  
  // Pętla do parsowania kątów oddzielonych spacjami
  while (servo_idx < NUM_SERVOS && last_index < args.length()) {
    current_index = args.indexOf(' ', last_index);
    String angle_str;
    
    if (current_index == -1) {
      angle_str = args.substring(last_index);
      last_index = args.length(); // Koniec linii
    } else {
      angle_str = args.substring(last_index, current_index);
      last_index = current_index + 1;
    }
    
    // Zapisz kąt (sprawdzanie poprawności nie jest scisle, ale konwertowanie jest bezpieczne)
    int angle = angle_str.toInt();
    if (angle >= 0 && angle <= 180) {
      frame_store[current_frame_count][servo_idx] = angle;
      servo_idx++;
    } else {
      // Jeśli kąt jest niepoprawny, przerywamy i zgłaszamy błąd
      Serial.print("Blad: Niepoprawny kat (0-180) dla serwa ");
      Serial.print(servo_idx + 1);
      Serial.println(" podczas zapisu klatki.");
      return; 
    }
  }

  if (servo_idx == NUM_SERVOS) {
    Serial.print("Klatka ");
    Serial.print(current_frame_count);
    Serial.println(" zapisana.");
    current_frame_count++;
  } else {
    Serial.println("Blad: Nie otrzymano pelnych danych dla wszystkich serw.");
  }
}

// P (Playback)
void handlePlayback() {
  if (current_frame_count == 0) {
    Serial.println("Blad: Brak zarejestrowanych klatek do odtworzenia.");
    return;
  }
  
  Serial.print("Rozpoczynam odtwarzanie ");
  Serial.print(current_frame_count);
  Serial.println(" klatek, 3 razy.");
  
  // Odtwarzanie 3 razy
  for (int repeat = 0; repeat < 3; repeat++) {
    Serial.print("Petla odtwarzania nr: ");
    Serial.println(repeat + 1);

    // Przechodzenie przez wszystkie zapisane klatki
    for (int frame = 0; frame < current_frame_count; frame++) {
      for (int i = 0; i < NUM_SERVOS; i++) {
        int angle = frame_store[frame][i];
        servos[i].write(angle);
        current_positions[i] = angle; // Aktualizacja pozycji
      }
      delay(500); // 500 ms opóźnienia między klatkami
    }
    
    delay(1000); // 1 sekunda opóźnienia między powtórzeniami
  }

  Serial.println("Odtwarzanie zakonczone.");
}