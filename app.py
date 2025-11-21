import serial
import time
import threading
from flask import Flask, render_template_string, request, jsonify

# --- Konfiguracja Arduino ---
# UWAGA: ZMIEŃ TEN PORT NA WŁAŚCIWY!
# Przykłady: 'COM3' (Windows) lub '/dev/ttyUSB0', '/dev/cu.usbmodem14101' (Linux/Mac)
PORT = '/dev/cu.usbserial-1130'
BAUDRATE = 9600
LICZBA_SERW = 4  # Zdefiniowanie liczby serw

# Zmienne globalne przechowujące stan połączenia
ser = None
serial_lock = threading.Lock()
is_connected = False


# --- Inicjalizacja Połączenia ---
def init_serial():
    global ser, is_connected
    with serial_lock:
        # Zamykamy poprzednie połączenie, jeśli istnieje
        if ser and ser.is_open:
            try:
                ser.close()
            except Exception:
                pass  # Ignorujemy błędy zamykania

        try:
            # Użycie funkcji serial.Serial() do otwarcia portu
            ser = serial.Serial(PORT, BAUDRATE, timeout=0.5, write_timeout=0.5)
            # Dajemy czas na resetowanie Arduino po otwarciu portu
            time.sleep(2)
            is_connected = True
            print(f"--- Sukces: Połączono z Arduino na porcie {PORT} ---")
            return True
        except serial.SerialException as e:
            is_connected = False
            ser = None
            print(f"--- Błąd połączenia: Arduino jest offline lub port {PORT} jest zajęty. ---")
            print(f"Szczegóły błędu: {e}")
            return False


def wyslij_komende(komenda):
    global is_connected
    if not is_connected or ser is None:
        print(f"Błąd: Nie można wysłać komendy '{komenda}'. Brak aktywnego połączenia.")
        return False

    with serial_lock:
        try:
            # Wysyłanie komendy z znakiem nowej linii
            ser.write((komenda + '\n').encode('utf-8'))
            # Krótka przerwa między komendami
            time.sleep(0.01)
            return True
        except serial.SerialTimeoutException:
            print("Błąd zapisu: Przekroczenie limitu czasu.")
            return False
        except Exception as e:
            print(f"Krytyczny błąd podczas wysyłania danych: {e}")
            # Zakładamy, że połączenie zostało przerwane
            is_connected = False
            return False


# Inicjalizacja Flask
app = Flask(__name__)

# --- Interfejs HTML (Pionowe, Szerokie Paski Postępu) ---
HTML_INTERFACE = f"""
<!DOCTYPE html>
<html>
<head>
    <title>STEROWANIE ROBOTEM</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        /* Styl dla pionowego suwaka */
        input[type=range].vertical-slider {{
          -webkit-appearance: none;
          -moz-appearance: none;
          appearance: none;
          width: 300px; /* Długość poziomego elementu (po obrocie będzie wysokością) */
          height: 25px; /* Szerokość paska - niezmieniona */
          background: #d3d3d3;
          outline: none;
          border-radius: 0; 
          margin: 0; 
          padding: 0;

          /* Obracanie suwaka, aby był pionowy */
          transform: rotate(270deg); 
          transform-origin: 50% 50%;
        }}

        /* Styl dla ścieżki (track) w Chrome/Safari/Edge - używamy do pokazania 'postępu' */
        input[type=range].vertical-slider::-webkit-slider-runnable-track {{
            width: 100%;
            height: 25px; 
            cursor: pointer;
            /* Użycie zmiennej CSS do dynamicznego ustawiania niebieskiego wypełnienia */
            background: linear-gradient(to right, #2563eb 0%, #2563eb var(--progress-percent), #d3d3d3 var(--progress-percent), #d3d3d3 100%);
            border-radius: 0; 
        }}

        /* Ukrycie uchwytu (thumb) dla czystszego wyglądu paska postępu */
        input[type=range].vertical-slider::-webkit-slider-thumb {{
          -webkit-appearance: none;
          appearance: none;
          width: 0; 
          height: 0;
        }}

        /* Styl dla uchwytu (thumb) w Firefox - musi być ustawiony, nawet jeśli ma zerowe wymiary */
        input[type=range].vertical-slider::-moz-range-thumb {{
          width: 0;
          height: 0;
          visibility: hidden; 
        }}

        /* Styl dla paska postępu w Firefox */
        input[type=range].vertical-slider::-moz-range-progress {{
             background-color: #2563eb; 
             border-radius: 0;
        }}

    </style>
</head>
<body class="bg-gray-100 p-6 min-h-screen flex flex-col items-center">
    <div class="max-w-3xl w-full bg-white shadow-xl rounded-lg p-8">
        <h2 class="text-4xl font-extrabold text-blue-700 mb-6 border-b-4 border-blue-200 pb-3">⚙️ STEROWANIE ROBOTEM ({LICZBA_SERW} Serwa)</h2>

        <div id="connection-bar" class="flex justify-between items-center p-4 mb-6 rounded-lg transition-colors">
            <span id="connection-status" class="font-bold text-lg">Status Połączenia: ROZŁĄCZONO</span>
            <button id="connect-btn" onclick="connectArduino()" class="bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded transition-colors">
                Połącz z Arduino ({PORT})
            </button>
        </div>
        <div id="status" class="text-sm text-gray-600 mb-4">Akcja: Oczekiwanie.</div>
        <hr class="my-6">

        <h3 class="text-xl font-semibold text-gray-700 mb-4">1. Sterowanie Ręczne (Paski)</h3>
        <form id="servo-controls" class="flex justify-around gap-2 p-4 bg-blue-50 rounded-lg">
            {''.join([f'''
            <div class="servo-container flex flex-col items-center min-w-[120px] p-1 bg-white rounded-lg shadow-xl border border-gray-200">
                <div class="flex flex-col items-center h-full">
                    <span id="val{i}" class="angle-display font-bold text-2xl text-blue-600 mb-4">90</span><span class="text-lg">°</span>

                    <div class="slider-wrapper h-80 flex items-center justify-center my-4 relative">
                        <input type="range" min="0" max="180" value="90" id="servo{i}" 
                               class="vertical-slider" oninput="updateRangeValue({i})">
                        <div class="absolute inset-y-0 w-full flex flex-col justify-between items-center pointer-events-none">
                            <span class="text-xs text-gray-500 transform rotate-90 translate-x-12">0°</span>
                            <span class="text-xs text-gray-500 transform rotate-90 -translate-x-12">180°</span>
                        </div>
                    </div>
                </div>
                <div class="servo-label font-semibold text-gray-800 mt-4">Serwo {i}</div>
            </div>
            ''' for i in range(1, LICZBA_SERW + 1)])}
        </form>

        <hr class="my-6">

        <h3 class="text-xl font-semibold text-gray-700 mb-4">2. Rejestracja i Odtwarzanie</h3>

        <div class="controls-group flex items-center gap-4 mb-6">
            <button id="learn-btn" onclick="toggleLearnMode()" disabled class="bg-indigo-500 hover:bg-indigo-700 text-white font-bold py-2 px-4 rounded transition-colors disabled:opacity-50">
                Włącz / Wyłącz Tryb Nauki (L)
            </button>
            <button id="record-btn" onclick="saveFrame()" disabled class="bg-green-500 hover:bg-green-700 text-white font-bold py-2 px-4 rounded transition-colors disabled:opacity-50">
                Zapisz Klatkę (F)
            </button>
            <span id="frame-counter" class="text-lg font-medium text-gray-800 ml-4">Klatki: 0</span>
        </div>

        <div class="controls-group flex items-center gap-4 p-4 bg-gray-50 rounded-lg border border-gray-200">
            <label for="repeat-count" class="font-medium text-gray-700">Liczba powtórzeń:</label>
            <input type="number" id="repeat-count" min="1" max="100" value="3" 
                   class="w-20 p-2 border border-gray-300 rounded text-center focus:ring-blue-500 focus:border-blue-500">

            <button id="playback-btn" onclick="startPlayback()" disabled class="bg-red-500 hover:bg-red-700 text-white font-bold py-2 px-4 rounded transition-colors disabled:opacity-50 ml-4">
                Odtwórz Sekwencję (P)
            </button>
        </div>
    </div>


    <script>
        let isLearning = false;
        let frameCount = 0;
        let isConnected = false; 
        const NUM_SERVOS = {LICZBA_SERW}; // Używamy zmiennej z Pythona

        window.onload = () => {{
            checkConnectionStatus();
            // Inicjalizacja wizualizacji paska postępu
            for (let i = 1; i <= NUM_SERVOS; i++) {{
                updateRangeValue(i);
            }}
        }};

        function updateConnectionStatus(connected) {{
            isConnected = connected;
            const statusDiv = document.getElementById('connection-status');
            const connectionBar = document.getElementById('connection-bar');

            statusDiv.textContent = connected ? 'Status Połączenia: POŁĄCZONO' : 'Status Połączenia: ROZŁĄCZONO';

            // Zmiana stylu dla lepszej wizualizacji statusu
            connectionBar.classList.remove('bg-red-100', 'bg-green-100', 'text-red-700', 'text-green-700');
            connectionBar.classList.add(connected ? 'bg-green-100' : 'bg-red-100');
            connectionBar.classList.add(connected ? 'text-green-700' : 'text-red-700');

            const disableState = !connected;
            document.getElementById('learn-btn').disabled = disableState;
            document.getElementById('playback-btn').disabled = disableState;
            document.getElementById('repeat-count').disabled = disableState;


            // Włączanie/wyłączanie kontrolek dla serw
            for (let i = 1; i <= NUM_SERVOS; i++) {{
                const input = document.getElementById('servo' + i);
                if (input) {{
                    input.disabled = disableState;
                }}
            }}

            if (!connected) {{
                document.getElementById('record-btn').disabled = true;
                isLearning = false;
            }}
        }}

        function checkConnectionStatus() {{
            fetch('/api/status')
                .then(response => response.json())
                .then(data => updateConnectionStatus(data.is_connected))
                .catch(error => {{
                    console.error("Błąd sprawdzania statusu serwera:", error);
                    updateConnectionStatus(false);
                }});
        }}

        async function connectArduino() {{
            document.getElementById('status').textContent = 'Akcja: Próbuję połączyć...';
            try {{
                const response = await fetch('/api/connect_arduino', {{ method: 'POST' }});
                const data = await response.json();
                updateConnectionStatus(data.is_connected);
                document.getElementById('status').textContent = data.message;
            }} catch (error) {{
                console.error("Błąd połączenia z serwerem:", error);
                document.getElementById('status').textContent = 'Błąd: Nie można połączyć się z serwerem Flask.';
                updateConnectionStatus(false);
            }}
        }}

        function updateRangeValue(index) {{
            const range = document.getElementById('servo' + index);
            const valSpan = document.getElementById('val' + index);
            const angle = range.value;
            valSpan.textContent = angle;

            // WIZUALIZACJA PASKIEM POSTĘPU
            // Obliczamy procent i ustawiamy zmienną CSS do rysowania gradientu
            const progressPercent = (angle / 180) * 100;
            range.style.setProperty('--progress-percent', `${{progressPercent}}%`);

            if (!isLearning && isConnected) {{
                // Automatyczne wysyłanie komendy S do podglądu ruchu
                sendCommand(`S ${{index}} ${{angle}}`, index);
            }}
        }}

        async function sendCommand(command, servoIndex = null) {{
             if (!command.startsWith('S ')) {{
                 document.getElementById('status').textContent = `Akcja: Wysyłanie: ${{command}}`;
             }}

             try {{
                 const response = await fetch('/api/send_command', {{
                     method: 'POST',
                     headers: {{ 'Content-Type': 'application/json' }},
                     body: JSON.stringify({{ command: command }})
                 }});
                 const data = await response.json();

                 if (!command.startsWith('S ')) {{
                     document.getElementById('status').textContent = `Akcja: ${{data.status}}`;
                 }} 
                 else if (servoIndex !== null) {{
                      document.getElementById('status').textContent = `Akcja: Podgląd ruchu Serwo ${{servoIndex}}.`;
                 }} else {{
                      document.getElementById('status').textContent = `Akcja: ${{data.status}}`;
                 }}
             }} catch (error) {{
                 console.error("Błąd wysyłania komendy:", error);
                 document.getElementById('status').textContent = 'Błąd: Nie udało się wysłać komendy do serwera.';
             }}
        }}

        function toggleLearnMode() {{
            if (!isConnected) {{
                document.getElementById('status').textContent = 'Błąd: Musisz być połączony z Arduino, aby wejść w tryb Nauki!';
                return;
            }}

            isLearning = !isLearning;
            const learnBtn = document.getElementById('learn-btn');
            const recordBtn = document.getElementById('record-btn');

            if (isLearning) {{
                frameCount = 0;
                document.getElementById('frame-counter').textContent = 'Klatki: 0';
                learnBtn.textContent = 'Wyłącz Tryb Nauki';
                recordBtn.disabled = false;
                document.getElementById('status').textContent = 'Akcja: TRYB NAUKI AKTYWNY. Ustaw pozycje i ZAPISZ (F).';

                // Wyslij komende L (Learn) do Arduino
                sendCommand('L');

            }} else {{
                learnBtn.textContent = 'Włącz Tryb Nauki (L)';
                recordBtn.disabled = true;
                document.getElementById('status').textContent = 'Akcja: Tryb Nauki WYŁĄCZONY. (Gotowy do odtwarzania lub ręcznej kontroli).';
            }}
        }}

        function saveFrame() {{
            if (!isLearning || !isConnected) return;

            let frameData = [];
            for (let i = 1; i <= NUM_SERVOS; i++) {{
                frameData.push(document.getElementById('servo' + i).value);
            }}

            // Format komendy dla Arduino: F 90 45 120 70
            const command = 'F ' + frameData.join(' ');

            sendCommand(command);
            frameCount++;
            document.getElementById('frame-counter').textContent = 'Klatki: ' + frameCount;
            document.getElementById('status').textContent = 'Akcja: Klatka zapisana. Oczekuje na kolejną pozycję.';
        }}

        function startPlayback() {{
             if (!isConnected) {{
                document.getElementById('status').textContent = 'Błąd: Musisz być połączony z Arduino, aby odtwarzać!';
                return;
            }}

             // Pobranie liczby powtórzeń
             const repeatCount = document.getElementById('repeat-count').value;

             document.getElementById('status').textContent = `Akcja: Rozpoczynam odtwarzanie (${{repeatCount}}x). Wysyłam P ${{repeatCount}}.`;

             // Format komendy dla Arduino: P [liczba_powtórzeń]
             const command = `P ${{repeatCount}}`;
             sendCommand(command);
        }}
    </script>
</body>
</html>
"""


# --- Punkty Końcowe (Endpoints) ---

@app.route('/')
def index():
    """Główna strona, wyświetla interfejs."""
    return render_template_string(HTML_INTERFACE, port=PORT, LICZBA_SERW=LICZBA_SERW)


@app.route('/api/connect_arduino', methods=['POST'])
def handle_connect():
    """Obsługa próby połączenia z Arduino."""
    success = init_serial()
    if success:
        return jsonify({"is_connected": True, "message": "Połączono pomyślnie!"})
    else:
        return jsonify({"is_connected": False,
                        "message": f"Nie udało się połączyć. Upewnij się, że port {PORT} jest poprawny i Arduino jest podłączone."})


@app.route('/api/status', methods=['GET'])
def get_status():
    """Zwraca aktualny status połączenia do interfejsu."""
    return jsonify({"is_connected": is_connected})


@app.route('/api/send_command', methods=['POST'])
def handle_command():
    """Odbiera komendy JSON z przeglądarki i wysyła je do Arduino."""
    data = request.json
    command = data.get('command')

    if command:
        success = wyslij_komende(command)
        if success:
            # W przypadku komend 'S' (podgląd) nie chcemy zbyt często spamować logów
            if command.startswith('S '):
                return jsonify({"status": "OK"}), 200
            return jsonify({"status": f"Wysłano: {command}"}), 200
        else:
            return jsonify(
                {"status": f"Błąd: Brak połączenia lub błąd transmisji. Spróbuj się ponownie połączyć."}), 500

    return jsonify({"status": "Błąd: Brak komendy"}), 400


# --- Uruchomienie Serwera ---

if __name__ == '__main__':
    # Próbujemy połączyć się raz na starcie
    init_serial()

    # Wyświetlamy instrukcje dla użytkownika
    print("\n" + "=" * 50)
    print("Serwer Flask startuje. Otwórz przeglądarkę pod adresem:")
    print("             http://127.0.0.1:5000/")
    print(f"Będzie próbował łączyć się z portem: {PORT}")
    print(f"!!! Pamiętaj: Zmień wartość zmiennej PORT w pliku app.py !!!")
    print("=" * 50 + "\n")

    # Uruchamiamy aplikację
    app.run(host='127.0.0.1', port=5000, debug=False)  # Ustawiamy debug=False dla większej stabilności.