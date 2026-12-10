# Tasks

## 1. Причина потери

- [x] 1.1 Заменить в `.gitignore` шаблоны `lib/` и `lib64/` на якорные `/lib/`, `/lib64/`.
  Проверка: `git check-ignore -v frontend/src/lib/icd.ts` не находит правила, `git check-ignore -v
  backend/.venv/lib` по-прежнему игнорируется правилом `.venv`. — Результат: `frontend/src/lib/`
  виден git как неотслеживаемый, `backend/.venv/lib` остаётся игнорируемым.

## 2. Правила МКБ

- [x] 2.1 Восстановить `frontend/src/lib/icd.ts`: `ICD_FORMAT_HINT`, `normalizeIcd`,
  `parseIcdInput` (тип `ParsedIcd`), `sortByIcdMatch` с сопоставлением по границе сегмента.
  Проверка: тест `src/lib/icd.test.ts` — нормализация регистра и краёв, отказ для `I1` и
  «гипертензия», разбор строки с запятыми и опечаткой, сортировка по совпадению кода. — Результат:
  13 проверок, все зелёные.

## 3. Форматирование

- [x] 3.1 Восстановить `frontend/src/lib/format.ts`: `formatSize`, `formatDateTime`,
  `formatProgress`. Проверка: тест `src/lib/format.test.ts` — `3 202 485` → `3,1 МБ`, единицы
  `Б`/`КБ`/`МБ`, дата в формате `ДД.ММ.ГГГГ`, прогресс в процентах; тест строки библиотеки
  `GuidelineRow.test.tsx` зелёный. — Результат: `GuidelineRow` показывает `3,1 МБ`, дата в формате
  `ДД.ММ.ГГГГ, ЧЧ:ММ`.

## 4. Поиск по клинрекам

- [x] 4.1 Восстановить `frontend/src/lib/guidelineSearch.ts`: `matchesGuidelineQuery` по названию,
  файлу и кодам МКБ, без учёта регистра, по всем словам запроса. Проверка: тест
  `src/lib/guidelineSearch.test.ts` — совпадение по названию, файлу и коду, пустой запрос,
  отсутствие совпадения. — Результат: 5 проверок, `ChatPage.test.tsx` зелёный.

## 5. Просмотрщик: масштаб, подсветка, клавиатура

- [x] 5.1 Восстановить `frontend/src/lib/zoom.ts`: `MIN_SCALE`, `MAX_SCALE`, `DEFAULT_SCALE`,
  `zoomIn`, `zoomOut`, `fitScale`. Проверка: тест `src/lib/zoom.test.ts` — шаг масштаба, зажим
  границ, подгонка по ширине и защита от нулевой ширины. — Результат: 5 проверок.
- [x] 5.2 Восстановить `frontend/src/lib/bbox.ts`: тип `BBox`, `bboxesToRects` через
  `viewport.convertToViewportPoint` (в pdfjs-dist 6 метода `convertToViewportRectangle` нет).
  Проверка: тест `src/lib/bbox.test.ts` с подменённым viewport — порядок и размеры
  прямоугольников, пустой список. — Результат: `tsc` собирает `PdfViewer` без ошибок типа.
- [x] 5.3 Восстановить `frontend/src/lib/viewerKeys.ts`: `isTextFieldTarget`, `resolveViewerKey`.
  Проверка: тест `src/lib/viewerKeys.test.ts` — стрелки и `PageUp`/`PageDown`, `+`/`−`, `Home` с
  цитатой и без, молчание в поле ввода, `isTextFieldTarget` для якоря и `div` с `contenteditable`.
  — Результат: 8 проверок в jsdom.

## 6. Проверка сборки и набора

- [x] 6.1 Прогнать `npm run test`, `npm run lint`, `npm run build`. Проверка: 32 тестовых файла
  проходят, линтер без замечаний, `tsc -b && vite build` собираются. — Результат: 38 файлов и 306
  тестов проходят, `eslint` без замечаний, сборка `dist/` собирается (2320 модулей).
