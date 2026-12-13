# M5 · Notatki do prezentacji Valentine on messy Kaggle tables

Notatki do dziesięciu slajdów, wyniki, mianowniki i odpowiedzi na pytania. Liczby pochodzą z archiwum M5, protokół v3. Różnice wyników podano w punktach procentowych (p.p.). [Prezentacja PowerPoint](../reports/M5%20%C2%B7%20Valentine%20on%20messy%20Kaggle%20tables.pptx) · [Raport M5 w PDF](../reports/milestone5-report.pdf) · [Pochodzenie wyników v3](../evaluation/m5/v3/PROVENANCE.md)

## 1–2. Pytanie badawcze

Czy dopasowanie kolumn wytrzymuje zmiany nagłówków i formatów danych? Sprawdzamy, kiedy NormalisedComa pomaga na udokumentowanych parach tabel z Olist i Instacart. Osobno badamy tłumaczenia portugalskich i angielskich etykiet kategorii w Olist.

NormalisedComa łączy sygnał nazw z COMA z podobieństwem Jaccarda zbiorów wartości po czyszczeniu. Każdy sygnał ma wagę 0,5. Matcher odrzuca kandydatów poniżej mediany dodatnich wyników. Valentine COMA z włączonymi instancjami używa TF-IDF dla wartości oraz dwukierunkowej selekcji najlepszych dopasowań. [Opis metody](../reports/milestone5-report.html) · [Protokół](../evaluation/m5/protocol.yaml)

## 3. Co pokazało przejście z jednego ziarna na dziesięć

W M4, przy ziarnie 42 i kumulatywnym L2, Recovery@1 wyniosło 51,4% dla NormalisedComa i 48,6% dla COMA. Wyłączenie czyszczenia liczb i jednostek obniżało wynik o 8,3 p.p. Kontrola odtworzenia M4 porównała 420 rekordów w każdym trybie i potwierdziła zgodność 22 wspólnych kolumn wynikowych. [Wyniki M4](extension.md#m4-matcher-evaluation) · [Kontrola odtworzenia M4](../evaluation/m5/m4_reproduction_check.csv)

W M5, dla ziaren 42–51, przewaga pełnego NormalisedComa nad COMA wyniosła średnio **+0,6 p.p.** przy równych wagach par. Różnica zmieniała znak między ziarnami, a po zastosowaniu równych wag korespondencji wyniosła **−8,9 p.p.** Względem Jaccarda efekt był dodatni w **9 z 10 ziaren**, ze średnią **+8,2 p.p.** przy równych wagach par. [Porównania sparowane](../evaluation/m5/v3/paired_differences.csv)

## 4. Projekt i trzy porównania

- **9 600 uruchomień** = 12 par tabel × 5 poziomów × 2 tryby × 8 konfiguracji × 10 ziaren. Osiem par pochodzi z Olist, cztery z Instacart. Wszystkie 9 600 kluczy wystąpiło dokładnie raz i żadne uruchomienie nie zakończyło się błędem.
- Tabela A jest źródłem poddawanym zakłóceniom. Czysta tabela B dostarcza kolumn kandydatów. Każda konfiguracja w danym ziarnie dostaje te same dane. Próbkowanie zwykle używa wspólnego klucza. Dwie pary bez klucza używają stałego początku tabel, a rozłączne części Instacart prior/train próbkowane są niezależnie.
- Osiem konfiguracji to Valentine COMA, Valentine Jaccard, pełny NormalisedComa, cztery warianty wyłączające po jednej regule i konfiguracja kontrolna v3 bez czyszczenia. Cztery reguły dotyczą wielkości liter i interpunkcji, dat, liczb i jednostek oraz znaczników braków danych.

[Protokół](../evaluation/m5/protocol.yaml) · [Kompletność uruchomień](../evaluation/m5/v3/grid_check.csv) · [Próbkowanie i liczebności](../evaluation/m5/v3/sampling_summary.csv)

| Porównanie | Co mierzy | Wynik |
| --- | --- | --- |
| Konfiguracja v3 bez czyszczenia względem Valentine COMA | Zgodność konfiguracji kontrolnej używającej punktacji i selekcji COMA | Identyczne pary kolumn, kolejność i punktacje w 1 200/1 200 uruchomień. Różnica Recovery@1 to 0,0 p.p. |
| Pełny NormalisedComa względem wariantu z wyłączonymi tylko liczbami i jednostkami | Wpływ jednej reguły przy stałej punktacji i selekcji NormalisedComa | +3,5 p.p. na kumulatywnym L2 przy równych wagach par. Zmiana w 8/120 kombinacji pary i ziarna. |
| Pełny NormalisedComa względem Valentine COMA | Porównanie matcherów, które różnią się czyszczeniem, punktacją wartości i selekcją | +0,6 p.p. przy równych wagach par i −8,9 p.p. przy równych wagach korespondencji na kumulatywnym L2. |

W v2 wariant z wyłączonymi wszystkimi regułami zachowywał Jaccarda i medianę dodatnich punktacji. Był ablacją wszystkich reguł w ramach NormalisedComa. W v3 konfiguracja z tym samym identyfikatorem używa punktacji i selekcji COMA, by sprawdzić zgodność z COMA. Historyczna różnica v2 wynosiła +3,5 p.p. na L2. Wartość +3,5 p.p. na slajdzie 6 odnosi się do odrębnej ablacji liczb i jednostek. [Kontrola zgodności COMA](../evaluation/m5/v3/coma_parity_check.csv) · [Korekta v2 → v3](m5.md#correction-protocol-v3) · [Historyczny wariant v2](../evaluation/m5/v3/historical_v2_control/)

## 5. Jak czytać wykres Recovery@1

Recovery@1 oznacza odsetek udokumentowanych korespondencji, dla których właściwa kolumna docelowa jest pierwsza w rankingu dla kolumny źródłowej. Na wykresie każda para ma równą wagę. Linia pokazuje średnią z dziesięciu ziaren, a pasmo rozpiętość od najmniejszego do największego wyniku dla pojedynczego ziarna.

Lewy panel pokazuje tryb kumulatywny, w którym zakłócenia się nakładają. Prawy panel pokazuje tryb atrybucji, w którym każdy poziom stosuje własne operatory do danych wejściowych. L0 to dane oryginalne, L1 zmienia nagłówki, L2 format wartości, L3 dodaje szum w wartościach, a L4 na tych danych zmienia etykiety kategorii. [Wykres Recovery@1](../reports/figures/m5_recovery.svg) · [Dane wykresu](../evaluation/m5/v3/summary_by_matcher.csv) · [Operatory L0–L4](../corruption/ladder.yaml)

## 6. Tabela porównań sparowanych

W każdym ziarnie porównujemy te same pary. Przy równych wagach par każda z 12 par liczy się tak samo. Przy równych wagach korespondencji każda z 18 udokumentowanych korespondencji liczy się tak samo. Na kumulatywnym L2 pełny NormalisedComa osiąga 49,6% Recovery@1 przy równych wagach par, COMA 49,0%, a Jaccard 41,4%.

| Poziom kumulatywny | Od pełnego NormalisedComa odejmujemy | Średnia na parę | Zakres po ziarnach | Ziarna + / 0 / − | Średnia na korespondencję |
| --- | --- | ---: | ---: | ---: | ---: |
| L1 | COMA | +5,8 | −5,6 do +25,0 | 6 / 0 / 4 | −3,3 |
| L2 | COMA | +0,6 | −23,6 do +22,2 | 7 / 0 / 3 | −8,9 |
| L2 | Jaccard | +8,2 | −2,8 do +25,0 | 9 / 0 / 1 | +2,2 |
| L2 | NormalisedComa bez czyszczenia liczb i jednostek | +3,5 | −4,2 do +11,1 | 5 / 4 / 1 | +3,3 |
| L4 | COMA | +3,6 | −20,8 do +22,2 | 8 / 0 / 2 | −4,4 |

[Porównania sparowane](../evaluation/m5/v3/paired_differences.csv) · [Średnie Recovery@1](../evaluation/m5/v3/summary_by_matcher.csv) · [Mianowniki](../evaluation/m5/v3/denominators.csv)

## 7. Ablacja czyszczenia

Na kumulatywnym L2 wyłączenie czyszczenia liczb i jednostek zmienia Recovery@1 w ośmiu ze 120 kombinacji pary i ziarna. Trzy zmiany pochodzą z Instacart products/aisles, dwie z Olist customers/sellers, a trzy z Instacart prior/train, w tym jedna na korzyść wariantu z wyłączoną regułą. Po pominięciu products/aisles średnia różnica maleje z +3,5 do +1,1 p.p. Wyłączenie dowolnej z pozostałych trzech reguł nie zmienia wyniku na kumulatywnym L2. [Wykres ablacji](../reports/figures/m5_ablation_pairs.svg) · [Opis wyników ablacji](m5.md#results)

## 8. Tłumaczenie etykiet i próba na kolumnach

Dla każdej z 71 portugalskich etykiet Olist metoda szereguje 71 angielskich etykiet. Top-1 i Top-3 to liczby zapytań, w których poprawna etykieta mieści się na pierwszym miejscu lub w pierwszej trójce. MRR to średnia odwrotność pozycji prawidłowej etykiety.

| Metoda | Top-1 / 71 | Top-3 / 71 | MRR |
| --- | ---: | ---: | ---: |
| Dokładna równość po normalizacji | 7 | 7 | 0,099 |
| RapidFuzz fuzz.ratio | 41 | 48 | 0,649 |
| multilingual-e5-small | 60 | 65 | 0,887 |

Przetasowanie z zachowaniem prawidłowego mapowania pozostawia wyniki wyszukiwania takie same. Po zniszczeniu mapowania E5 uzyskuje 0/71 w Top-1 i 3/71 w Top-3. Na poziomie kolumn dodanie sygnału semantycznego pozostawia angielską kolumnę na 2. miejscu dla L0 i na 3. miejscu dla kumulatywnego L2. Na L0 niezwiązana kolumna typu płatności osiąga podobieństwo semantyczne 0,85, a prawidłowa kolumna angielska 0,91. [Wyniki etykiet](../evaluation/m5/v3/diagnostics/translation_summary.json) · [Zachowanie mapowania](../evaluation/m5/v3/diagnostics/translation_summary_order_invariant42.json) · [Zniszczenie mapowania](../evaluation/m5/v3/diagnostics/translation_summary_shuffled42.json) · [Wyniki kolumnowe](../evaluation/m5/v3/diagnostics/semantic_case_summary.json)

## 9–10. Wnioski i odpowiedzi na pytania

- **Co można powiedzieć o COMA?** Kolejność matcherów na kumulatywnym L2 zależy od ważenia. Pełne porównanie mierzy łączny efekt różnic między matcherami. Wkład pojedynczej reguły mierzymy ablacją przy stałych pozostałych elementach NormalisedComa.
- **Co dominuje w danych?** Na każde ziarno przypada 11 korespondencji S1 o podobnych nazwach, 6 korespondencji S2 o różnych nazwach i 1 korespondencja S3. Na kumulatywnym L2 Recovery@1 dla NormalisedComa i COMA wynosi odpowiednio 53,6% i 48,2% w S1 oraz 30,0% i 66,7% w S2. W S3 oba wyniki wynoszą 0. S4 oznacza negatywne przykłady stanowiące pułapki.
- **Co rzeczywiście zrobił L4?** W audycie dla ziarna 42 tylko operator category_recode zmienił wartości, łącznie 20 000 komórek w czterech kolumnach. Spośród 18 korespondencji dziewięć mierzalnych miało podobieństwo zbiorów wartości poniżej 0,5 zarówno na L3, jak i na L4. Sześć było niemierzalnych z powodu niejednoznacznych nagłówków.
- **Gdzie jest DistributionBased?** W osobnej diagnostyce dla L0 w archiwum M5. Z 12 prób 9 się powiodło, a 3 zakończyły błędem solvera. Porównania sparowane obejmują konfiguracje z pełnego zestawu uruchomień.
- **Jak daleko można uogólnić wyniki?** Obejmują udokumentowane pary Olist i Instacart oraz konkretny protokół zakłóceń. Trzeci zbiór, drugie mapowanie tłumaczeń i lepsze odróżnianie podobnych, ale niepowiązanych kolumn to kierunki dalszej pracy.

[Wyniki według typu korespondencji](../evaluation/m5/v3/strata.csv) · [Audyt L4](../evaluation/m5/v3/diagnostics/l4_summary.json) · [Pokrycie DistributionBased](../evaluation/m5/v3/diagnostics/distribution_based_summary.json) · [Indeks liczb z filtrami i mianownikami](../evaluation/m5/v3/headline_evidence.csv)

## Odtworzenie wyników

Z głównego katalogu repozytorium, po przygotowaniu środowiska i lokalnych danych:

    uv run --locked python -m swsn.download --offline --only olist instacart
    m5_out=$(mktemp -d)
    uv run --locked python -m swsn.m5 --out "$m5_out" grid
    uv run --locked python -m swsn.m5 --out "$m5_out" verify
    uv run --locked python -m swsn.m5 --out "$m5_out" parity
    uv run --locked python -m swsn.m5 --out "$m5_out" summarize

[Przygotowanie danych](../data/README.md) · [Dokumentacja eksperymentu M5](m5.md)
