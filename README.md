# Power Monitor New (power-monitor-new)

Super-lekki monitor poboru mocy komputera w czasie rzeczywistym, oparty o interfejs **Intel RAPL** (`/sys/class/powercap/intel-rapl`) i dostępny z sieci lokalnej (LAN).

Aplikacja automatycznie wykrywa wszystkie dostępne domeny RAPL (procesor, rdzenie, pamięć RAM itp.) i serwuje interaktywny, nowoczesny dashboard oraz surowy punkt końcowy JSON.

## Key Features (Główne Funkcje)
* **Intel RAPL Core Read:** Odczyt zużycia energii w mikrodżulach (`energy_uj`) z automatyczną obsługą i korekcją przepełnienia licznika (overflow).
* **Dynamic Domain Discovery:** Automatyczne wykrywanie wszystkich dostępnych sensorów (`package-0`, `core`, `dram` itd.) bez sztywnego kodowania nazw domen. Jeśli dana domena (np. `dram`) jest niedostępna na poziomie sysfs, program nie zgłasza błędów i po prostu ją pomija.
* **Dual Endpoint Server:**
  * `/` – Nowoczesny, minimalistyczny, responsywny dashboard HTML w ciemnym motywie (Dark Mode) z wykresem kroczącym (rolling line chart) opartym o Chart.js.
  * `/metrics.json` – Surowy punkt końcowy JSON z metrykami przeznaczony dla systemów downstream, skryptów lub modeli LLM.
* **No Root Required:** Działa na uprawnieniach zwykłego użytkownika (w większości nowoczesnych dystrybucji Linux pliki RAPL `energy_uj` są czytelne bez `sudo`).
* **Environment Configuration:** Wygodna parametryzacja za pomocą zmiennych środowiskowych.

---

## Tech Stack
* **Backend:** Python 3.11+ / Flask (minimalna liczba zależności)
* **Frontend:** Vanilla HTML5 / CSS3 (szklisty motyw - Glassmorphism) + Chart.js via CDN dla wykresów w czasie rzeczywistym.
* **Dependencies:** `Flask`

---

## Configuration (Zmienne Środowiskowe)
Możesz dostosować działanie programu ustawiając następujące zmienne środowiskowe przed uruchomieniem:

| Zmienna | Domyślna wartość | Opis |
| :--- | :--- | :--- |
| `PM_HOST` | `0.0.0.0` | Adres IP, na którym nasłuchuje serwer Flask. |
| `PM_PORT` | `5000` | Port, na którym nasłuchuje serwer. |
| `PM_UPDATE_MS` | `1000` | Częstotliwość próbkowania i odczytu sensorów w milisekundach. |
| `PM_HISTORY` | `60` | Rozmiar bufora historii (liczba próbek przechowywanych w pamięci). |
| `PM_DISABLE_RA0`| `false` | Ustawienie na `1` lub `true` powoduje pominięcie głównego sensora `intel-rapl:0`. |

---

## Setup & Running (Instalacja i Uruchomienie)

### 1. Klonowanie / przejście do katalogu projektu:
Przejdź do folderu z projektem:
```bash
cd /home/veno/Projects/power-monitor-new
```

### 2. Instalacja zależności:
Zaleca się użycie wirtualnego środowiska (virtualenv):
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Uruchomienie aplikacji:
```bash
python3 app.py
```

Serwer domyślnie uruchomi się na porcie `5000` i będzie dostępny pod adresem:
* **Dashboard:** [http://localhost:5000/](http://localhost:5000/)
* **Metryki JSON:** [http://localhost:5000/metrics.json](http://localhost:5000/metrics.json)

---

## RAPL Interface Verification (Weryfikacja Sensora)
Aplikacja wymaga dostępu do interfejsu sysfs Intel RAPL. Możesz sprawdzić obecność sensorów na swojej maszynie za pomocą polecenia:
```bash
ls -la /sys/class/powercap/intel-rapl/
```
Jeśli katalog nie istnieje, oznacza to, że Twoja platforma sprzętowa nie wspiera interfejsu RAPL lub odpowiedni moduł jądra Linux (`intel_rapl_common` / `intel_rapl_msr`) nie został załadowany. W takim wypadku serwer poinformuje o braku wsparcia i zakończy działanie przy starcie.
