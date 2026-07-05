# power-monitor-new

## Created
2026-07-05 via Discord

## Spec (Source of Truth)

- Goal: Super-lekki monitor poboru mocy komputera w czasie rzeczywistym, oparty o Intel RAPL (`/sys/class/powercap/intel-rapl`) i dostępny z sieci lokalnej.
- Key Features:
  - [x] Odczyt zużycia energii z RAPL (`energy_uj`) z poprawą na overflow.
  - [x] Wykorzystanie wszystkich dostępnych domów (package-0, core, dram jeśli dostępne – jeśli brak dostępu do dram, program powinien to odczytać i nie konfigurować pola excode'owo).
  - [x] Serwowanie dwóch punktów końcowych HTTP: `/metrics.json` (surowy JSON do LLM / downstream) i `/` (dashboard HTML).
  - [x] Minimalistyczny, responsywny dashboard HTML w jednym pliku: wykresy zużycia paczkami CPU, podsumowanie aktualnego poboru (W), historyczne okno (np. ostatnie 60s), informacje o dyli i flagę niedostępnego sensoru.
  - [x] Konfiguracja przez zmiennes środowiskowe: `PM_HOST`, `PM_PORT`, `PM_UPDATE_MS`, `PM_HISTORY`, `PM_DISABLE_RA0`.
  - [x] Brak konieczności roota przy zwykłym odczycie RAPL (`energy_uj` jest czytelny dla zwykłego użytkownika).
  - [x] Prosty setup: `pip install -r requirements.txt`, `python app.py`. Brak dodatkowych usług.
- Out of Scope:
  - Wsparcie dla nie-intelowych platform, jeśli nie ma `intel-rapl` – wyświetl wyraźny komunikat i zakończ.
  - Zewnętrzne auth / TLS / zdalny dostęp przez internet.
  - Trwałe magazynowanie historycznych danych na dysku.
  - Obsługa innych niż sysfs źródeł pomiarów (np. USV/ATEN).

## Tech Stack
- Language: Python 3.11+
- Framework: Flask (tylko backend, minimalny kod)
- Frontend: Vanilla HTML + persistent rolling chart bez zewnętrznych bibliotek JS, jeśli to możliwe; w ostateczności CDN lightweightowo.
- Testing: ręczne + możliwy pytest jeśli łatwy do dodania.

## Key Structure
- app.py - backend Flask + odczyty RAPL
- templates/index.html - jednowymiarowy dashboard
- requirements.txt - zależności
- AGENTS.md - ten plik

## Architectural Decisions
- 2026-07-05: Start from scratch, nowy repo, nie powtarzać poprzednich projektów. Nowa konwencja nazewnicza, bez dziedziczenia poprzednich benchmarków/UI.

## Change Log
- 2026-07-05: Wdrożenie podstawowej wersji aplikacji: serwer Flask (app.py), dashboard HTML (templates/index.html) z wykresami Chart.js, obsługa interfejsu Intel RAPL, requirements.txt oraz README.md.

## Session Log
- 2026-07-05: Discussed requirement for a brand-new lightweight local power monitor based on Intel RAPL, lan-accessible dashboard + metrics JSON. Confirmed available sysfs paths and prepared clean repo `power-monitor-new`. First agy run failed due to shell quoting; retry planned with simpler one-shot `agy --print`.
