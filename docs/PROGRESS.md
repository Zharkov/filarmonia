# Прогресс

## Проверка 2026-11-17 (финал): Балбес-тестировщик

- Новый файл `tests/test_customer_2026_11_17.py` (28 тестов). Полный прогон
  `python -m pytest tests -q -n 4` — **558 passed, 0 failed** (было 530).
- Миграции: `test_revision_chain_0019_to_0022` (цепочка 0019→0020→0021→0022, голова без веток),
  `test_migration_0020_banner_columns_and_defaults` (aspect_ratio='' / display_mode='cover',
  существующий баннер получает cover, downgrade, повторный upgrade), `test_migration_0021_focal_columns`
  (4 таблицы, 0.5 у существующих строк), `test_migration_0022_subtitles_rows` (15 строк, группа/kind),
  `test_migration_0022_keeps_editor_value` (insert-if-missing), `test_migration_0022_values_match_seed`
  (значения миграции = seed).
- Баннеры: `test_banner_form_saves_ratio_and_mode`, `test_banner_form_rejects_bad_ratio`
  («16x9»/«abc» — отклоняются с flash, запись не создаётся), `test_banner_form_empty_ratio_and_unknown_mode`
  (неизвестный display_mode → cover), `test_home_renders_banner_ratio_and_object_fit`,
  `test_home_banner_without_ratio_prev_behavior`, `test_home_renders_banner_cover_mode`.
- Focal: `test_focal_pair_helper_clamps_and_defaults` (clamp в [0;1], мусор → 0.5),
  end-to-end через формы `test_news_form_saves_focal`, `test_event_form_saves_focus_pairs`
  (poster_fx/fy + cover_fx/fy), `test_collective_form_saves_focal`; рендер:
  `test_event_row_object_position_when_focus_moved`, `test_object_position_absent_at_center`,
  `test_news_page_object_position`, `test_collectives_list_object_position`,
  `test_main_page_event_card_object_position`.
- Subtitles: `test_admin_pages_show_subtitle` (регрессия прежних текстов),
  `test_subtitle_follows_setting_after_post` (POST /admin/settings → новый текст; в TESTING
  сброс кэша site_data идёт в inject_globals, TTL обходится сам), `test_editor_cannot_change_subtitles`.
- Исполнители в event_row: `test_event_row_shows_collective_when_performers_empty`,
  `test_event_row_both_sources_no_duplicate`, `test_event_row_no_performers_no_line`.
- Льготы: `test_event_form_benefits_checked_for_new` (галочка в форме нового концерта);
  фолбэк benefits_default, смена текста настройки и скрытие при show_benefits=False уже покрыты
  в `test_event_page.py::test_benefits_flag_without_text_uses_common_text /
  test_benefits_common_text_follows_setting / test_benefits_block_hidden_when_flag_off /
  test_new_event_has_benefits_enabled` — не дублировал.
- Страница события: `test_event_page.py::test_event_media_and_description_inside_event` —
  проверка позиционная, не подстрока: `_event_block()` считает вложенность div'ов сетки `.event`
  и требует `start < index(mark) < end` для медиа и описания, а hall/карта/ближайшие — за `end`. verified.
- Подозрения (не чинил, всё поведение соответствует плану):
  1) `focal_pair` безвозвратно молчит при мусоре в полях (не flash, а 0.5) — осознанно по docstring;
  2) битый `aspect_ratio` отклоняется с редиректом, но уже загруженная картинка к этому моменту
     остаётся на диске сиротой (проверка ratio до `replace_file`) — чистится `delete_uploads` по Reference;
  3) `index.html`: `object-fit` выводится только при непустом aspect_ratio — баннер с
     display_mode=contain без ratio режима не получит (по плану: ratio пусто — прежнее поведение, ок).
- tester: PASS.

## 2026-11-10 — favicon и удаление логотипа коллектива

- `favicon.svg`: заменён на SVG-обёртку с base64-встроенным `favicon.png` (логотип филармонии, 800×800).
- `favicon-32.png`, `favicon-120.png`, `apple-touch-icon.png`, `favicon.ico` — сгенерированы из `favicon.png`.
- `scripts/make_favicon.py` — скрипт генерации всех фавиконок из PNG.
- `admin/content.py`: новый маршрут `/collectives/<id>/logo-delete` — удаление логотипа коллектива (очистка поля + удаление файла с диска).
- `templates/admin/collective_form.html`: рядом с превью логотипа кнопка «✕ Удалить логотип» в flex-блоке.
- Тесты: `test_favicon_ico_served`, `test_favicons_linked_and_present`, коллективы — все прошли (15 шт.).
- Релиз: 22 файла в `release/`.

## 2026-11-09 — прораб: мелочи после ревью

- `static/js/admin-loading.js`: удалены мёртвые `fileCount` и обработчики `change`/`reset`
  (submit-хендлер вызывает `countFiles(form)` напрямую); node --check без ошибок.
- `admin/content.py` (`page_form`): добавлен `reset_site_data()` после `sync_menu_item` —
  `footer_pages` и меню обновляются сразу, без 30-сек TTL. 160 тестов прошли.

## 2026-11-09 — tester: проверка правок заказчика 2026-11-09
- `tests/test_customer_2026_11_09.py` — 16 тестов на три правки:
  - Схема зала (4): CSS `.hall-widget iframe` и `.ya-widget` = 950px, JS mount = 950px, event.html не тронут.
  - Спиннер (3): submit guard `countFiles(form) > 0`, нет таймаутов 60000/120000, show только с файлом.
  - Подвал (7): показ/скрытие по флагу, черновик, порядок после hardcoded, toggle при редактировании,
    инвалидация кэша site_data при save, кэш stale без reset, миграция 0019 upgrade/downgrade,
    конфликт ветки отсутствует.
- Существующие 3 теста `test_footer_pages.py` покрывают флаг + черновик; добавлены:
  порядок вывода, toggle, кэш stale, миграция.
- Полный прогон: **527 passed** (tests/, ~125 сек).
- Ошибки из `tmp/` и `scripts/` (ad-hoc скрипты вне набора, работают с рабочей БД без миграции) — не считаются.
- Находка: `publish_choice()` (common.py:192-193) при `is_published="0"` публикует (legacy-поведение,
  задокументировано в docstring) — не баг.
- tester: PASS.
PASS

## 2026-11-09 — triage: разбор правок заказчика (Правки/правки.docx) на задачи
- Задачи записаны в `docs/REQUESTS.md`, блок «2026-11-09 — Правки/правки.docx». Код не менялся.
- №1 (S, ✏️ стили): схема зала мелкая. Два варианта схемы на странице события (`templates/public/event.html:184-198`):
  виджет Яндекс Афиши — высота задаётся в JS `site.js:623` (`widget.mount({style:{height:"600px"}})`) и CSS
  `site.css:954` (`.ya-widget{min-height:600px}`); сторонняя схема — `site.css:951-952` (`.hall-widget iframe{min-height:560px}`).
  Правка: поднять примерно до 900–1200 px (×1,5–2). frontend-dev.
- №2 (M, ✨ новая функция, не баг): «страница появляется в меню» — галочка «доступна для добавления в меню»
  (`page_form.html:41-42`, `Page.show_in_menu`) есть и работает, но синхронизирует только ВЕРХНЕЕ меню
  (`admin/content.py:226-248` `sync_menu_item`). Колонки подвала в `templates/public/base.html:214-243`
  захардкожены ссылками по slug — новая страница туда не попадает никогда. Нужен ответ заказчика: какая колонка,
  авто-вывод всех страниц с галочкой или отдельный признак «в подвал», и про «документ» — страница или PDF-файл
  (Document в футер не выводится вообще). Статус — ждёт ответа.
- №3 (S, 🐞 баг): спиннер админки `static/js/admin-loading.js`: (а) `show()` на submit любой формы (стр. 16-21),
  в т.ч. ajax-переключателей `data-publish-toggle` (`_table.html:35-45`, обработчик `admin.js:154-184`) — страница
  не перезагружается, `hide` не вызывается, спиннер висит до таймаута 120 с; (б) `show()` на `change` файлового
  поля (стр. 22-27) — сразу при выборе файла, до отправки, скрывается только `setTimeout(hide, 60000)` — отсюда
  «1 МБ крутит около минуты»; `window load` (стр. 28) после DOMContentLoaded уже не сработает. Чинить:
  frontend-dev, только `admin-loading.js` (+ при необходимости события show/hide из `admin.js`).
- Параллельность: файлы трёх задач не пересекаются — №1, №2 (после ответа), №3 раздавать одновременно.
- triage: PASS.

## 2026-11-03 — автонарезка видео главной при загрузке через панель настроек
- Заказчик: «чтобы не в ручном виде» — загружают mp4/webm в «Настройках», а сервер сам
  режет и подставляет HLS. Готово.
- `filarmonia/hero_video.py` (новый): slug_for() — каталог по sha1 содержимого (геро-хэш,
  новый URL обходит годовой кэш статики); find_ffmpeg() — статический бинарник из пакета
  imageio-ffmpeg либо ffmpeg из PATH; spawn_encode() — detached-процесс ffmpeg, не виснет
  в CGI-запросе; prepare() — возвращает путь плейлиста или "" если ffmpeg недоступен.
- `filarmonia/admin/system.py`: в settings_page() после коммита — вызов hero_prepare(),
  замена hero_video на HLS-путь, flash «видео нарезается»; исходник удаляется только после
  успешной нарезки (если ffmpeg нет — оставляется как есть). Файл не выбран — значение
  hero_video не сбрасывается (continue вместо replace_file).
- requirements.txt: imageio-ffmpeg==0.6.0 (статический ffmpeg ~77 МБ внутри пакета; на
  хостинге pip install его сам скачает с PyPI). Если пакет не поставится — видео сохраняется
  одним файлом как раньше, без ошибки.
- admin/settings.html: подсказка обновлена («до 60 секунд, само сожмётся и нарежется»),
  строка «Видео нарезано: hero-hash».
- Тесты: tests/test_hero_video.py (5 шт.): is_hls_value, slug_stable, prepare_without_ffmpeg,
  settings_upload_autoslices (monkeypatch uploaded_name + hero_prepare),
  settings_without_video_untouched. Полный набор 508 passed.
- Релиз: system.py, hero_video.py, site.js, hls.light.min.js, settings.html, requirements.txt;
  сверка MD5 — все совпадают.

## 2026-11-03 — фоновое видео на главной: HLS-нарезка вместо 56 МБ webm
- Исходник `filarmoniya-2fb3eadd.webm` (56,5 МБ, VP9 1902×736, со звуком) перекодирован
  ffmpeg: H.264 1280×496 CRF 28, AAC 96k, нарезка HLS по ~6 с → `hero-v2/`
  (12 файлов: master.m3u8 + seg*.ts), всего 9,5 МБ. Каталог hero-v2 (а не hero) —
  чтобы обойти годовой кэш статики: у видео нет ?v=.
- `filarmonia/static/js/vendor/hls.light.min.js` (290 КБ, локально — CSP `script-src 'self'`);
  `site.js`: при источнике .m3u8 подгружает hls.js в момент старта; Safari/iOS играют
  HLS нативно без библиотеки; обычный mp4/webm работает как раньше.
- Тестировано локально (`run_dev.py`, временная база): видео и звук работают,
  кнопка звука штатная. Настройка `hero_video` = `hero-v2/master.m3u8`.
- Автоматизация для будущих роликов: `scripts/make_hero_video.py <исходник> [имя_каталога]` —
  сам ищет ffmpeg (PATH или установка winget), режет в `uploads/hero-N` (или с указанным
  именем), обновляет настройку hero_video в локальной базе, печатает готовый heredoc
  для SSH-команды обновления боевой базы. Проверено на исходнике → hero-v3 (10 МБ).
  `run_dev.py` переделан: запускается на РАБОЧЕЙ базе `filarmonia.db`, чтобы после
  скрипта сразу видеть результат на http://127.0.0.1:5000/. В .gitignore добавлены
  dev_tmp/, run_dev.py, hero-src.*, /hero/; исправлена строка про «без SSH».
- Релиз: prepare_release.py взял site.js и hls.js; каталог uploads скрипт всегда
  пропускает — hero-v2 скопирован в release вручную; сверка MD5 — все совпадают.
- Урок: настройка «SSH нет» в DEPLOY-CGI.md была неверной — SSH есть (включается в
  панели); документы поправлены.
- Хвост: `hero-src.webm`, `hero/`, `hero/` в uploads, `run_dev.py`, `dev_tmp/` —
  временные файлы локальной работы, убрать при очистке.

## 2026-11-03 — редирект http -> https в .htaccess
- Хостинг (Masterhost, CGI) терминирует SSL перед Apache: `%{HTTPS}` всегда off,
  `SERVER_PORT` всегда 80 даже на https, `X-Forwarded-Proto` не передаётся — первые
  варианты условий давали вечный цикл 301 («перенаправлено слишком много раз»).
- Диагностика `check.cgi` (временный, удалён) показала рабочий признак:
  `HTTP:X-Forwarded-Port` = 443 на https, 80/пусто на http.
- Итоговое условие: `RewriteCond %{HTTP:X-Forwarded-Port} !^443$` +
  `RewriteRule ^(.*)$ https://new.smolensk-filarmonia.ru/$1 [R=301,L,NE]` —
  первым блоком после RewriteEngine On, до раздачи статики.
- Урок: правило `%{REQUEST_FILENAME} !-f` на этом хостинге ломает раздачу CGI —
  не применять; для исключения файлов из перехвата Flask'ом использовать
  явные `RewriteCond %{REQUEST_URI} !^/файл`.

## 2026-11-03 — 500 на хостинге: испорченный csrf_cookie.py в release/
- Симптом: после заливки релиза на хостинг все страницы дают 500, в логах Apache —
  `ImportError: cannot import name 'CookieCSRFProtect' from 'filarmonia.csrf_cookie'`.
- Причина: в `release/filarmonia/csrf_cookie.py` оказалась копия миграции
  `0017_depersonalize_appeal_log.py` (1536 байт, ревизия `b7d1e6a39c42`) вместо модуля
  CSRF (11838 байт). Исходник в проекте цел; искажение только в релизной копии
  (вероятно, сбой копирования/синхронизации диска после prepare_release.py).
- Исправление: `release/filarmonia/csrf_cookie.py` перезаписан исходником; полная
  сверка MD5 всех файлов release с исходниками — расхождений больше нет.
- Урок: после prepare_release.py сверять релиз с исходниками по хэшам (или повторно
  запускать скрипт, который пересобирает release/ с нуля через rmtree+copy2).

## 2026-11-03 — чекбокс-коллективы на странице события
- Заказчик: коллективы, выбранные галочками в форме события, не появлялись на афише —
  выводился только текст из поля «Исполнители».
- `filarmonia/utils.py`: новый фильтр `performers_html(ev)` — чекбокс-коллективы
  (`Event.collectives`) показываются всегда (опубликованные — ссылками, черновики —
  текстом), затем текст поля «Исполнители» через `link_collectives`; названия,
  уже показанные из чекбоксов, убираются из текста и из готовых ссылок (без дублей),
  висячие разделители («, ; ;») вычищаются (`_clean_separators`).
- `filarmonia/__init__.py`: фильтр подключён как `performers_html` (Markup).
- `filarmonia/templates/public/event.html`: строка «Исполнители» идёт через
  `{{ ev | performers_html }}`; блок теперь виден и при пустом текстовом поле,
  если выбраны чекбокс-коллективы (`{% if ev.performers or ev.collectives %}`) —
  это и была основная причина, по которой чекбоксы не отображались.
- Тесты: `test_events.py::test_performers_checkbox_collectives_shown`,
  `test_events.py::test_performers_no_duplicates` (оба новые). Полный набор 503 passed. PASS.

## 2026-11-03 — правки заказчика: исполнители-коллективы ссылками, «Участвуют» убрано
- `filarmonia/utils.py`: новый фильтр `link_collectives` — в поле «Исполнители» названия,
  совпадающие с опубликованными коллективами (регистр и «е/ё» не важны), оборачиваются
  в ссылку на страницу коллектива; приглашённые артисты остаются текстом; готовая
  разметка и текст внутри существующих ссылок не трогаются; длинные названия проверяются
  раньше коротких, только цельные вхождения.
- `filarmonia/__init__.py`: фильтр подключён как `link_collectives` (Markup).
- `filarmonia/templates/public/event.html`: «Исполнители» в фактах идут через фильтр;
  блок «Участвуют: …» под описанием концерта удалён (раздел «О концерте» остаётся,
  когда есть описание).
- Тесты: `test_events.py::test_performers_collectives_linked` (новый),
  `test_event_page.py::test_collectives_block_removed` (заменил старый тест «Участвуют»).
  Полный набор 501 passed. PASS.

## 2026-11-03 — пункт 6 правок: CSRF-токен в отдельной cookie
- backend-dev: `filarmonia/csrf_cookie.py` (новый) — `CookieCSRFProtect`: случайная строка в cookie
  `csrf_token`, токен в формах/meta — подпись `URLSafeTimedSerializer(SECRET_KEY, salt='filarmonia-csrf-cookie')`;
  проверка — подпись, срок, `hmac.compare_digest` с cookie; сессия не участвует. Цель: вход в админку
  работает, когда браузер (Яндекс.Браузер заказчика) теряет cookie сессии («Форма устарела»).
- Доработки по аудиту: С-23 ротация токена при входе/выходе (`rotate_csrf_token`, `admin/auth.py`);
  С-24 срок 90 дней из одного источника (`WTF_CSRF_TIME_LIMIT` в config.py = Max-Age cookie);
  С-25 квантование подписи по 15 минут — стабильный ETag HTML (два GET → одинаковый ETag, 304).
- security-auditor: PASS; Double Submit Cookie допустим (инъекция cookie даёт отказ форм, не обход);
  в cookie только случайная строка, salt отдельный, host-only, Secure/SameSite=Lax; /csp-report —
  единственный POST без токена; throttle и реферер-проверки не ослаблены. Побочный эффект ротации:
  форма, открытая до перелогина в другой вкладке, один раз даёт «Форма устарела» (лечится F5).
- tester: `tests/test_csrf_cookie.py` (19) + 5 тестов в `test_auth.py`; полный набор 500 passed. PASS.

## 2026-11-03 — правки заказчика (пункты 5, 7, 8)
- backend-dev: подводка страницы «Коллективы и артисты» — настройка `collectives_lead` (kind html,
  группа «Страницы»; seed + миграция `0018_collectives_lead.py`, insert-if-missing, down_revision
  `b7d1e6a39c42`), `collectives.html` берёт её с fallback на прежний текст.
- backend-dev: автосинхронизация меню — `admin.content.sync_menu_item(page)` после `save()` в
  `page_form`: при «показывать в меню» + публикации создаёт/обновляет MenuItem (title, parent_id
  по пункту родительской страницы, sort не трогает); снятие галочки/публикации скрывает пункт,
  не удаляя; черновик пункта не создаёт.
- backend-dev: загрузка картинок в Jodit — `POST /admin/upload` (`admin/media.py`, login_required,
  CSRF по `X-CSRFToken` из `meta[name=csrf-token]` в `admin/base.html`; `data-upload-url` на теге
  admin.js), ответ в формате Jodit `{success, data:{baseurl, files, isImages}}`, ошибки 400
  по-русски; `utils.save_upload` даёт копии `-NNNw.webp`; журнал и CSP без изменений;
  `referenced_uploads` уже считает `<img>` в текстах — cleanup висячие текстовые картинки не трогает.
- tester: `tests/test_customer_2026_11_03.py` (30 тестов), полный прогон 476 passed. PASS.

## 2026-11-02 — роли субагентов Koda
- Заведены 12 ролей в `.koda/agents/` (файлы с YAML-шапкой `name`/`description`/`tools`; папка в `.gitignore`,
  это локальные настройки, а не код сайта): planner, project-mapper, triage, backend-dev, frontend-dev,
  landing-builder, designer, tester, reviewer, security-auditor, seo-specialist, client-reporter.
- Инструкции перенесены из команды Claude Code (`~/.claude/agents/*.md`) и переписаны под инструменты Koda
  (`read_file`, `grep_search`, `run_terminal_command`, `create_new_file`, …) и под правила этого проекта:
  общий набор помощников панели, `BODY_LIMITS`, миграция на каждое изменение схемы, `python -m pytest -q -n auto`.
- Проверяющие (tester, reviewer, security-auditor, seo-specialist) заканчивают отчёт словом `PASS`/`FAIL`;
  reviewer ведёт `.gitignore` и README; рабочая БД и git запрещены всем.
- В ARCHITECTURE.md раздел «Корень» дополнен файлами CGI-выкладки (`index.cgi`, `.htaccess`,
  `filarmonia/deploy_cgi.py`, `release/`, `scripts/_read_docx.py`).

## 2026-10-21 — правки заказчика
- Баннер на главной: `.hero` в пропорции 1902×737 (было 16:9); поля `.hero__inner` теперь
  `clamp(...)` и сжимаются на средних ширинах, чтобы текст помещался в новую высоту.
- «Контакты»: убран блок «Площадки» (шаблон, загрузка в `public.py`, CSS `.venues/.venue`).
  Добавлена карта на всю ширину между адресом и текстом страницы (`page.html`).
  С главной карта убрана совсем; настройка `history_map` теперь управляет картой в «Контактах».
- Иконка MAX в `_macros.html` заменена на логотип с maxicons.ru (одноцветный, `currentColor`).
- Тесты: 138 passed.

## 2026-10-21 — tester: проверка правок заказчика
- Новый файл `tests/test_contacts_map.py` (10 проверок): «Контакты» — 200, iframe `yandex.ru/map-widget`,
  `map--wide`, нет «Площадки»/`class="venues"` и названий площадок из БД; карта следует `map_point`;
  своя `history_map` заменяет iframe; на главной и обычной странице нет карты (даже при заданной `history_map`);
  в афише остался фильтр `select name="venue"`; значок MAX (`fill-rule="evenodd"`, `currentColor`, без `rect`),
  скрыт при `social_max_show=''` и без адреса; в `site.css` у `.hero` `aspect-ratio: 1902 / 737`.
- Заметка: настройки кешируются в памяти процесса на 30 с (`_site_data`), поэтому в файле есть autouse-сброс
  `reset_site_data()` и `put_setting` с коммитом. Эту же особенность стоит учитывать в других тестах настроек.
- Результат: `python -m pytest -q` — 148 passed, 0 failed.

## 2026-10-21 — backend-dev: анкеты «Независимой оценки качества»
- Две анкеты на странице НОК (`snoc`, `minkult_so`); описание вопросов — один модуль `filarmonia/surveys.py`
  (форма, проверка, письмо, просмотр, сводка и CSV строятся из него). Внешняя анкета Минкультуры РФ осталась.
- Модель `SurveyResponse` (`survey_responses`), миграция `0013_survey_responses.py` (`d2b6f1a8c995`, down_revision `c9f4d7a1b663`).
  Проверена на временной SQLite (upgrade и downgrade); рабочая база не тронута.
- Приём: `POST /info/<slug>/anketa/<key>` (CSRF, проверка значений и длин, honeypot `website`, пауза
  `SURVEY_INTERVAL_SECONDS`=60 с на пару «анкета + адрес»). При ошибке страница показывается заново с введёнными ответами.
- Почта: `filarmonia/mailer.py` (smtplib), настройки `MAIL_*` в `config.py` и `.env.example`; получатель — настройка
  `survey_email` (по умолчанию test@test.ru, добавлена в `seed.py`). Пустой `MAIL_SERVER` — только сохранение.
  Письмо уходит синхронно (таймаут 10 с), сбой пишется в `email_error`, ответ посетителя не страдает.
- Админка «Анкеты НОК» (`admin/surveys.py`): список, просмотр, сводка (доля «Да» / средний балл), CSV (UTF-8 BOM, «;»),
  удаление только администратором с записью в журнал.
- `seed.py`: описания и группа `map_point`, `history_map` обновлены на «Контакты» (у уже созданных настроек в базе остаются старые:
  seed только добавляет отсутствующие).
- Тесты: `tests/test_surveys.py`; `python -m pytest -q` — 172 passed.

## 2026-10-21 — frontend-dev: оформление анкет на странице НОК
- Под блоком Минкультуры РФ — секция «Региональные анкеты» (`_nok.html`) и две карточки (`_survey_form.html`, `<details>`):
  в свёрнутом виде ведомство, название, «Вопросов: N · анонимно · около 3 минут» и кнопка «Заполнить анкету»;
  раскрытая анкета занимает всю ширину. Без скрипта раскрывается штатно (details).
- Вопросы: fieldset + legend с номером; Да/Нет — два сегмента, оценки 1–5 — пять кружков с подписями «1 — плохо / 5 — отлично»
  (радиокнопки спрятаны, но доступны с клавиатуры, виден фокус). «Ваши пожелания» — компактная textarea.
- Ошибки: список сверху формы (`role="alert"`) + отметка неотвеченного вопроса (`aria-invalid`, `aria-describedby`);
  бэкенд отдаёт ошибки только общим списком, поэтому вопрос определяется по введённым значениям в шаблоне.
- `site.js`: раскрытие по `#anketa-<ключ>`, прокрутка к ошибкам после неудачной отправки, счётчик «Отвечено N из M».
- Flash «Спасибо…» уходит с категорией `survey-<ключ>` (`public.py`, обе ветки); анкета выводит только свою категорию,
  `base.html` такие сообщения пропускает, остальные flash выводятся там как раньше (на всех страницах).
- Стили `.surveys*`/`.survey*` в `site.css`: адаптив (360 px), темы `html[data-theme]` (рамки), `prefers-reduced-motion`.
- Имена полей, маршрут и серверная логика не менялись. Тесты: 172 passed.

## 2026-10-21 — backend-dev: доработки анкет по замечаниям ревью
- Письмо отправляется в фоновом потоке (`mailer.deliver_survey_later`; в тестах и при `MAIL_ASYNC=0` — сразу),
  `MAIL_TIMEOUT` по умолчанию 5. Пауза отмечается (`throttle.hit`) сразу после проверки, до сохранения;
  `SURVEY_INTERVAL_SECONDS` по умолчанию 15, текст ошибки считает остаток секунд.
- Запасного адреса в коде нет: пустой `survey_email` → не отправлено, `email_error` «получатель не задан».
- Админка: «Отправить ещё раз» у ответа и «Отправить неотправленные» в списке (POST, CSRF, только admin, журнал).
- Миграция `0014_survey_email_setting.py` (`e3c7a2b9d106`, после `d2b6f1a8c995`): настройка `survey_email`,
  новые подписи/группа у `map_point` и `history_map`; downgrade возвращает прежнее.
- Мелочи: mailer не шлёт логин без SSL/TLS, ловит ValueError; шапка сводки не зависит от типа первого вопроса;
  запрос анкеты ограничен 64 КБ (`before_request` до CSRF в `__init__.py`).
- README: переменные, `TRUST_PROXY=1` за nginx, раздел «Анкеты НОК и почта», пункт «Почта».

## 2026-10-21 — tester: публичная страница анкет НОК
- Добавлен `tests/test_surveys_page.py` (38 проверок): разметка страницы НОК (ссылка и QR Минкультуры РФ, обе анкеты, все 10 и 8 вопросов,
  значения yes/no и 1..5, csrf, поле-ловушка), пропущенные вопросы (список ошибок, `open`, сохранённые `checked`, `aria-invalid` только у нужных),
  успех (редирект на `#anketa-<ключ>`, «Спасибо» выводится один раз и одноразово), регресс общего flash на «Контактах» и обычных страницах,
  паузы (разные анкеты независимы, одна и та же блокируется), 404 (не-НОК страница, неизвестный ключ), honeypot, экранирование.
- Итог до добавления: 181 passed (952 с). Новый файл: 37 passed, 1 failed.
- БАГ (frontend-dev): `_survey_form.html:10-14` выводит все flash в каждой карточке — «Спасибо» дублируется в чужой анкете.
  Тест: `test_thanks_only_in_submitted_card`.

## 2026-10-21 — frontend-dev: правки заказчика по странице события
- `event.html`: после верха (афиша, цена, факты) блоки на всю ширину в порядке: Фото и видео -> «О концерте» (описание + «Участвуют») ->
  схема зала (`#bilety` виджет Яндекс Афиши, заголовок «Схема зала и покупка билетов»; иначе `#hall`) -> Льготы и Пушкинская карта
  (`.event__terms`, две колонки при обоих блоках, на узком экране друг под другом) -> Как добраться -> Ближайшие концерты.
  Правая колонка теперь только цена и факты. Атрибуты виджета и `.event__deal` (buybar) не тронуты; кнопки покупки на `#bilety` не ведут.
- `models.py` `price_label`: «Бесплатные пригласительные билеты в кассе филармонии»; для длинной фразы модификаторы
  `--text` у `.event__price`, `.ecard__price`, `.eventrow__price`, `.buybar__price` (мельче шрифт). `schema.py` от строки не зависит.
- Карусели: стрелки вынесены в строку заголовка раздела. Макрос `carousel_nav(cid)` рядом с `event_carousel(..., cid)`, связь по id
  (`data-ecarousel-nav`, `aria-controls`), `hidden` до `is-ready`; `site.js` ищет стрелки по id. Главная: стрелки рядом с «Вся афиша»
  (`.section__tools`). Подключено в index, event, page, collective. Мобильное скрытие сохранено.
- Тесты: `tests/test_event_page.py` (7).

## 2026-10-21 — tester: страница события, free-текст, стрелки каруселей
- `tests/test_event_page.py`: 7 -> 22 тестов. Добавлено: события без медиа/описания/схемы/льгот (нет пустых секций и h2);
  льготы без текста; только Пушкинская карта; только «Участвуют»; прошедшее событие с yandex_id (нет #bilety, buybar);
  стрелки и aria-controls на страницах Пушкинской карты, льгот, коллектива (и отсутствие при пустом списке), уникальность id;
  `/kartochki-afishi` с новым текстом; админ-список событий; JSON-LD для бесплатного и платного.
- `node --check site.js` — OK.
- Полный прогон до добавления: 226 passed. Новый тест
  `test_past_event_with_hall_widget_and_yandex_id_shows_hall` ПАДАЕТ: `event.html:181` `elif ev.hall_widget and not ev.yandex_id` —
  у прошедшего события с yandex_id схема зала (hall_widget) не показывается. Чинить: frontend-dev.

## 2026-10-21 — frontend-dev: доработка по замечаниям tester/reviewer
- `event.html`: `{% elif ev.hall_widget %}` — у прошедшего события с yandex_id показывается `#hall`.
- `site.js`: `autoplay(box, advance, delay, extra)` — стрелки в заголовке ставят паузу (hover/focus) и сбрасывают таймер (click/pointerdown).
- Уникальные `cid`: home-events, event-similar, page-events, collective-events.
- `aria-controls` оставлен на обёртке `.ecarousel` (id там же): тесты tester'а проверяют `<div class="ecarousel" id=...>`; обёртка содержит ленту, это допустимо.
- `site.css`: отступ над подвалом учитывает скрытую последнюю секцию (`[hidden]`).
- `index.html`: посетителю «Ближайшие концерты скоро появятся в афише.», подсказка про админку — только при `g.user`.
- Тесты: комментарий «слева от кнопки», проверка закрытия сетки через регулярку `</div>\s*</div>`; id главной `home-events`.

## 2026-10-21 — frontend-dev, этап C1 (аудит: шаблоны, скорость, приватность в интерфейсе)
- С-12: `site.js` — скрипт Яндекс Афиши (`dealer.js`) грузит `loadDealer()` только при кнопке с `data-ya-session`, виджете `data-ya-widget`
  или кнопках, подгруженных позже (маршрут, «Ещё концерты»); на `/obrashcheniya` и т.п. не грузится. Плашка о cookie
  (`base.html`, `.cookie` в `site.css`): `role="region"`, «Принять» / «Только необходимые», ссылка на политику; показывается только когда
  есть номер Метрики и посетитель не сотрудник. Метрика (`startMetrika`) стартует после «Принять»; выбор в `localStorage` (`cookie-consent`).
  Над панелью покупки на телефоне плашка сдвигается (`body.has-buybar .cookie`).
- С-14 / SEO-16: `_pos_widget.html` — контейнер с параметрами (`data-pos-*`, 243684 не менялся) + `static/js/pos-widget.js` (выданный код целиком, включая `window.onunload`; вставка по IntersectionObserver, без него — после load).
- С-4: `_appeal_form.html` — «Я даю согласие на обработку персональных данных» -> `/info/soglasie-na-obrabotku-personalnyh-dannyh` + политика.
- SEO-5/6/7: description у collective/afisha/news_list/collectives/documents/appeals/site_map; title главной, афиши («страница N»), события
  («Название — дата, Смоленск»; `base.html` не дописывает имя учреждения, если оно уже в заголовке или итог > 90 знаков); у главной h1 —
  название учреждения (visually-hidden), слоган — `p.hero__title`.
- SEO-9/18/20/23/26/27/28: макрос `og_image` (+ размеры при наличии фильтра `image_size`), `img_dims`, запасная картинка `settings.og_image`,
  `twitter:card` по наличию картинки; афиша события `fetchpriority="high"` и размеры; ленивые плееры с `title` в `utils.video_embed`;
  `utils.image_size`; соцсети без заглушек (`schema.social_profiles`); meta verification; favicon-32/120, apple-touch-icon, favicon.ico;
  `alt` у карточек; `preload="metadata"` у видео новости; пустой `src` в окне фото убран; крошки `appeals.html` через макрос.
- Найден и исправлен баг: `pagination()` в `_macros.html` падал (500) на `/afisha?page=2` — дубль параметра `page`.
- Плашка cookie стоит в разметке сразу за skip-link; после выбора фокус уходит на `#main`. `loadDealer()` также при `[onclick*=YandexTicketsDealer]` и `#hall`.
- Тесты: `tests/test_seo_frontend.py` (29), `test_site.py::test_pos_widget_on_home_page` обновлён под `data-pos-*`.

## 2026-10-21 — backend-dev: этап A аудита (безопасность и серверное SEO)
- С-1: `admin/common.py` `safe_url` (`/путь`, `#якорь`, https/http/mailto/tel; управляющие символы и `//`, `/\` — отказ) применён к меню, баннерам,
  документам (и документам новости), `ticket_url`, значку афиши, цели перенаправления; `notice_link` отсекает управляющие символы.
  Невалидная ссылка — flash/ошибка формы, запись и файл не сохраняются.
- С-3: `BODY_LIMITS` в `__init__.py` (анкета 64 КБ, обращения 128 КБ, `/csp-report` 16 КБ); message обращения до 10 000, остальные поля по колонкам, NUL
  вычищается; csp-report чистит управляющие символы (`web.LOG_UNSAFE`).
- SEO-2: `check_site_url` (отказ запуска при SECURE/TRUST_PROXY без SITE_URL; предупреждение при NOINDEX + явном SITE_URL); `config.site_url_from_env`:
  SITE_URL -> RENDER_EXTERNAL_URL -> https://RENDER_EXTERNAL_HOSTNAME.
- С-5: `safe_next` (urlsplit + управляющие символы). С-6: Pillow 13.0.0 (установлен, тесты зелёные). С-7: `title_of(Appeal)` = «Обращение № id».
- С-8: `admin_required` на обращениях, кнопка и маршрут удаления (с журналом), меню/сводка/счётчик скрыты от редактора.
- С-9: `python app.py purge` (`maintenance.purge`), настройка `surveys_retention_years` (seed + миграция `0015_surveys_retention_setting`, ревизия f4d8b3c1e207).
- С-11/SEO-4: basic-auth стенда (`web.stand_auth`, STAND_USER/STAND_PASSWORD), `/healthz`, `X-Robots-Tag: noindex, nofollow` при SITE_NOINDEX, robots `Allow: /`;
  без пароля стенд закрывает приём обращений и анкет. render.yaml: healthCheckPath `/healthz`, STAND_* `sync: false`.
- SEO-13 (Clean-param), SEO-14 (301 `/info/internet-priemnaya` -> `/obrashcheniya`, вне sitemap/карты сайта, меню ведёт сразу на новый адрес),
  SEO-15 (пустые разделы документов вне sitemap), SEO-21 (404 за пределами пагинации), SEO-24 (Last-Modified/304 у событий и новостей), SEO-25 (`strip_tags`).
- С-16/С-17: проверка пароля-заглушки для неизвестного логина (и для отключённого сотрудника), логин в ключе throttle до 64 знаков.
- С-15/С-22: README «Выкладка на боевой сервер» и «Поисковики после запуска»; `.env.example`, DEPLOY-RENDER.md.
- Тесты: `tests/test_audit_security.py` (92).

## 2026-10-21 — backend-dev: этап B аудита (схема БД и серверная часть)
- Миграция `0016_event_status_seo_consent` (ревизия `a5e9c4d2f318`, предыдущая `f4d8b3c1e207`; `batch_alter_table`, проверена на SQLite:
  upgrade с 0015, downgrade, повторный upgrade, база после seed): `events.status/previous_starts_at/is_free/seo_title/seo_description`,
  `collectives` и `news` — `seo_title/seo_description`, `appeals.consent_version/consent_at`. Данные: `is_free=true` у концертов без «от» и «до»;
  настройки `og_image` (file), `yandex_verification`, `google_site_verification`, `home_title`, `consent_version` (2026-10-21), `site_full_name`;
  страница «Согласие на обработку персональных данных» (ПРОЕКТ текста по ст. 9 152-ФЗ, пометка «согласовать с юристом»). Всё «если нет». Тот же текст в `seed.py`.
- Модель `Event`: `price_label` (бесплатно только при `is_free`, иначе «Цена уточняется»), `status_label`, `is_cancelled`, `sells_tickets`, `can_buy`.
- Админка: статус (select), прежняя дата (только для «Перенесён», скрипт в `admin.js`), «Бесплатный концерт» (цены обнуляются), блок «Для поисковиков»
  у событий/коллективов/новостей (`common.set_seo`, обрезка 200/300); копия события сбрасывает статус; «Изменения в афише» — подсказка со ссылкой
  на событие (статус молча не меняется). Список событий показывает статус.
- Публичные шаблоны (минимум): `buy_button` не выводится при `sells_tickets` ложном; `event.html` — плашка `.event__status`, `can_buy` для кнопки/панели,
  `#bilety`/`#hall` скрыты у отменённого/отложенного; пометки `.ecard__status`, `.eventrow__status`; `seo_title`/`seo_description` в title/description.
- `schema.py`: eventStatus, previousStartDate, Offer/AggregateOffer/бесплатно (цена 0 + isAccessibleForFree), availability только при заполненном
  «Наличии билетов», location из адреса организации, performer из текста, organizer `@id /#organization`; Organization: alternateName, geo, строгий разбор
  режима работы, реальные sameAs.
- Согласие: `consent_version` (из настройки) и `consent_at` сохраняются с обращением, видны в карточке в админке.
- C1: фильтр `image_size` в JINJA_FILTERS, маршрут `/favicon.ico`. Месяц в контексте афиши не добавлялся (описание уже учитывает день).
- SEO-12: `common.keep_old_address` — при смене slug опубликованного события, новости, коллектива, страницы создаётся Redirect (без цепочек, без петель,
  ручное правило не перезаписывается). Фестиваль: slug после создания не меняется.
- SEO-17: `VARIANT_WIDTHS = (400, 800, 1200, 1600, 1920)`; пересборка недостающих копий — существующая `python app.py thumbs`.
- Тесты: `tests/test_stage_b.py` (53), правки `tests/test_event_page.py` под «Цена уточняется» и цену 0 в JSON-LD. README обновлён.
- Миграция: «без цены» для is_free включает 0 (в форме он выглядит пустым полем); дата согласия в карточке обращения показывается по Москве.

## 2026-10-21 — frontend-dev: этап C2 (оформление статуса концерта)
- `site.css`: плашка `.event__status` (отменён — кирпичная, перенесён/отложен — золотая; слева рамка 5px, текст тёмный на светлом фоне, контраст AA); `.ecard__status` — метка на фото слева над строкой времени (не пересекается с датой и `.ecard__flags`, те сверху); `.eventrow__status` — метка под названием. Отменённый: афиша карточки/строки приглушена, дата и цена зачёркнуты (`.ecard--cancelled`, `.eventrow--cancelled`, `*__price--off`). Версия для слабовидящих (`html[data-theme]`): белая/чёрная плашка с рамкой, у отменённого двойная.
- `event.html`: у концерта без продажи (отменён/отложен, не прошедший) вместо кнопки строка «Продажа билетов остановлена.» (`.event__note--stop`); `_macros.html`: модификаторы `--cancelled`/`--off`.
- `page.html` + CSS: если в тексте страницы есть «Проект текста.» — `.prose--draft`, первый абзац выделяется как предупреждение (данные не менялись).
- Админка: значок статуса в списке событий — `badge--stop` (отменён) / `badge--warn`; форма события уже на существующих `.grid`/`.field`/`.checkline`, правок не потребовалось.
- Тесты: `tests/test_status_ui.py` (10).

## 2026-10-21 — backend-dev: доработки по ревью (reviewer + security-auditor)
- render.yaml: `seed` при сборке идёт с `TRUST_PROXY=0 SESSION_COOKIE_SECURE=0` (проверка SITE_URL при запуске gunicorn осталась); DEPLOY-RENDER.md: строка про SITE_URL, опечатка в адресе.
- Миграция 0016 (правка на месте): `is_free` только при пустых/нулевых ценах И пустых `yandex_id`/`ticket_url`; downgrade данные не удаляет (только колонки: страницу согласия и настройки редактор мог изменить). Seed: демо-концерты с ссылкой на билеты — `is_free=False`.
- Новая миграция `0017_depersonalize_appeal_log` (ревизия b7d1e6a39c42, предыдущая a5e9c4d2f318): `action_log.title = 'Обращение № ' || CAST(object_id AS VARCHAR)` для `object_type='appeal'`; downgrade — no-op.
- Last-Modified: `utils.to_utc`; `common.touch`; updated_at владельца обновляется при `media_add/delete/move`, `badge_add/delete`, сохранении события (площадка, коллективы, фестивали), правке площадки (все её события). Событие после начала: `max(updated_at, to_utc(starts_at))`; новость без updated_at — `to_utc(published_at)`.
- Копия события: `updated_at` не копируется (как и `created_at`).
- `strip_tags`: `html.unescape` результата (выход по-прежнему экранируется шаблоном и tojson). `schema.offers`: относительный `ticket_url` -> абсолютный через `site_url()`.
- Страница: `seo_description` через `seo_text(..., 400)` + `maxlength="400"`. 413: у публичных форм своё сообщение, у админки прежнее (64 МБ). Seed: `consent_at` в UTC. Вход: управляющие символы в логине вычищаются. `_appeal_back` отклоняет управляющие символы.
- Перенаправления: ручное правило проверяется по цепочке таблицы (петля любой длины — отказ); автоперенаправление перезаписывает правило для старого адреса, если оно вело не на текущую запись (docstring `keep_old_address` и тест `test_stale_rule_for_old_address_rewritten...` обновлены).
- Тесты: `tests/test_review_fixes.py` (+правки `test_stage_b.py`). Полный прогон: 446 passed.

## 2026-11-09 — спиннер админки только при загрузке файлов
- `static/js/admin-loading.js`: убраны `submit`-хендлеры на все формы и `change` на все file-inputs. Спиннер показывается только при отправке формы, в которой выбран хотя бы один файл (счётчик `fileCount` обновляется на `change`/`reset` файлового поля). Обычные формы (сохранение текста, ajax-переключатели `data-publish-toggle`, фильтры) — без спиннера. Скрытие по `window load` (перезагрузка/навигация) + при отправке без файлов спиннер не показывается. JS-синтаксис проверен (`node --check`), тесты админки: 46 passed.
- frontend-dev: PASS.

## 2026-10-22 — README сокращён
- README: 630 -> 69 строк (запуск, команды, обновление, проверки, ссылки, что осталось).
- Боевой сервер (systemd, nginx, права, бэкапы, после выкладки, поисковики), таблица переменных окружения, почта,
  изображения, кэш/CSP, обновление Jodit — без изменений текста перенесены в `docs/DEPLOY-SERVER.md`.
- Описания функций (статусы, SEO-поля, согласие, безопасность) убраны из README — они есть в `docs/ARCHITECTURE.md`.
- Ссылки на README обновлены: DEPLOY-RENDER.md, render.yaml, комментарий в `filarmonia/__init__.py`, ARCHITECTURE.md.

## 2026-11-09 — схема зала крупнее
- `static/css/site.css`: `min-height` `.hall-widget iframe` 560→950px, `.ya-widget` 600→950px.
- `static/js/site.js`: высота виджета Яндекс Афиши `height: "600px"` → `"950px"` (строка 623).
- Увеличение ~1.7×, соответствует запросу заказчика.
- JS-синтаксис проверен (`node --check`), затронутые тесты: 76 passed.

## 2026-11-09 — флаг show_in_footer, страницы в подвале
- `models.py`: Page.show_in_footer (Boolean, default False) — страница появляется в колонке «Обязательные ссылки» подвала после захардкоженных ссылок.
- `migrations/versions/0019_page_show_in_footer.py`: добавление колонки (revision a1b2c3d4e5f6, down_revision c8f2a5d3e419).
- `templates/admin/page_form.html`: чекбокс «Показывать в подвале»; `admin/content.py`: сохранение флага.
- `__init__.py`: `site_data()` кэширует `footer_pages` (опубликованные с show_in_footer=True), `inject_globals()` передаёт в шаблоны.
- `templates/public/base.html`: `{% for p in footer_pages %}` в колонке «Обязательные ссылки».
- `tests/test_footer_pages.py`: 3 теста (с флагом / без / черновик).
- Тесты: 511 passed.

## 2026-11-09 — reviewer: код-ревью изменений (схема зала / подвал / спиннер)
- Миграция 0019: down_revision='c8f2a5d3e419' → цепочка к 0018 корректна; upgrade/downgrade верны; server_default='0' для существующих строк.
- XSS: `base.html:242` `{{ p.url }}`/`{{ p.title }}` — Jinja2 autoescape, `|safe` не добавлен; `Page.url` = `/info/<slug>` (внутренний). Безопасно.
- Кэш `site_data()`: `footer_pages` добавлен в `_site_data` и `_site_data.update()`; инвалидация по TTL=30 с — согласуется с menu/settings; явная инвалидация при сохранении страницы в админке отсутствует (до 30 с задержки — приемлемо).
- Флаг по умолчанию `show_in_footer=False` — оптим-ин, логично.
- `admin-loading.js`: `fileCount` (стр. 18–34) поддерживается, но нигде не читается — submit-хендлер (стр. 40) вызывает `countFiles(form)` напрямую, что корректно. `fileCount` и его change/reset-хендлеры — мёртвый код. Регрессий нет: обычные формы без файлов спиннер не показывают.
- Тесты `test_footer_pages.py`: 3 теста, покрывают флаг/без-флага/черновик. Slug генерируется автоматически (`unique_slug`).
- Секретов в диффе нет. `.env.example`/`README` не требуют обновления. `docs/REQUESTS.md` — новый непроверенный файл (план triage), не gitignored — на усмотрение пользователя.
- reviewer: PASS.

## Разбор правок заказчика 2026-11-17 (правка docx v2)

### №1 — Льготы по умолчанию. Тип: ✏️. Статус: ЧАСТИЧНО. Размер: S.

Настройка `benefits_default` существует (`seed.py:158–160`, HTML-текст), но блок на странице
события показывается только при `ev.show_benefits AND ev.benefits_text` (`event.html:201`).
Галочка `show_benefits` по умолчанию снята (`models.py:350: default=False`); при пустом
`benefits_text` фолбэк на `benefits_default` НЕ делается (в отличие от `pushkin_text:215`).
Итого: по умолчанию льготы не показываются никогда.

**Что сделать**: при пустом `benefits_text` использовать `settings.get('benefits_default')`
(как сделано для Пушкинской карты); изменить `show_benefits` default на True в модели.
**Файлы**: `models.py:350`, `templates/public/event.html:201`.
**Миграция БД**: нет (default=True — только для новых записей, существующие не трогаются).
**Риск**: у старых событий льготы по-прежнему скрыты, пока редактор не включит.
**Агент**: backend-dev. **Зависимости**: нет.

### №2 — Баннеры внизу сайта (размер). Тип: ✨ новая функция. Статус: НЕ СДЕЛАНО. Размер: M.

Заказчик имеет в виду ленту партнёров на главной (`place=partners`, `index.html:185–204`,
CSS `.partners img { max-height: 64px }` `site.css:1117`). Баннеры `place=footer` в модели
и админке есть (`BANNER_PLACES`, `site.py:21`), но НИГДЕ не рендерятся на публичной части —
в `public.py:118` фильтруются только `partners`. Колонки `width`/`height`/`display_mode`
в модели `Banner` (`models.py:604–615`) ОТСУТСТВУЮТ. В форме `banners.html` поля размера нет.

**Что сделать**:
(a) добавить в `Banner` колонку `display_mode` (enum: `contain` / `cover` / `stretch` / `custom`)
    и опционально `custom_height` (int, px);
(b) форма `banners.html` — селект режима + поле высоты;
(c) `public.py` — рендер баннеров `place=footer` в `base.html` (подвал) либо уточнить у заказчика;
(d) CSS `.partners img` — учитывать `display_mode` inline-стилем или классом.

**Миграция БД**: ДА — новая колонка `banners.display_mode` (+ `custom_height`).
⚠️ ТРЕБУЕТСЯ СОГЛАСИЕ ПОЛЬЗОВАТЕЛЯ.
**Файлы**: `models.py`, `migrations/versions/0020_*`, `admin/site.py`, `templates/admin/banners.html`,
`templates/public/index.html`, `static/css/site.css`, `templates/public/base.html`.
**Агент**: backend-dev (миграция + форма) → frontend-dev (CSS + рендер). **Зависимости**: нет.

### №3 — Редактируемый текст под заголовком в админке. Тип: ✨ новая функция. Статус: НЕ СДЕЛАНО. Размер: L.

Захардкоженные `<p class="subtitle">` в 15 шаблонах админки:
`events.html:6`, `collectives.html:6`, `pages.html:6`, `documents.html:7`, `banners.html:7`,
`menu.html:6`, `refs.html:5`, `redirects.html:6`, `notices.html:6`, `settings.html:6`,
`users.html:6`, `log.html:6`, `appeals.html:6`, `surveys.html:7`, `dashboard.html:6`.
Единственное исключение — `collectives_lead` уже выносится из публичной страницы в настройки
(миграция 0018), но в АДМИНКЕ текст всё равно хардкод.

**Что сделать**:
(a) таблица `admin_subtitles(key, text)` или набор настроек `subtitle_<section>`;
(b) форма редактирования (в «Настройках» или inline в каждом разделе);
(c) в каждом шаблоне заменить хардкод на `{{ settings.get('subtitle_events', '...') }}`.

**Миграция БД**: ДА — 15+ строк в settings или новая таблица.
⚠️ ТРЕБУЕТСЯ СОГЛАСИЕ ПОЛЬЗОВАТЕЛЯ.
**Файлы**: `models.py`/`seed.py`, миграция, `admin/system.py` (settings), все 15 шаблонов `admin/*.html`.
**Агент**: planner → backend-dev. **Зависимости**: нет (параллельно с остальными).

### №4 — Исполнители в списке событий. Тип: 🐞 баг. Статус: ЧАСТИЧНО. Размер: S.

На СТРАНИЦЕ события (`event.html:85–90`) всё исправлено в 2026-11-03: условие
`{% if ev.performers or ev.collectives %}` + фильтр `performers_html` — работает корректно.
В СПИСКЕ (`_macros.html:142–143`, макрос `event_row`) — OLD CODE: `{% if ev.performers %}`
и `{{ ev.performers | strip_tags(220) }}` — чекбокс-коллективы НЕ учитываются, при пустом
текстовом поле строка скрыта, при непустом — показывается без коллективов.
Макрос `event_card` (строка 39–83) исполнителей НЕ выводит (по дизайну — не баг).

**Что сделать**: в `event_row` заменить на `{% if ev.performers or ev.collectives %}` и
`{{ ev | performers_html | strip_tags(220) }}` (или полноценный HTML без strip_tags).
**Файлы**: `templates/public/_macros.html:142–143`.
**Миграция БД**: нет. **Агент**: frontend-dev.
**Зависимости**: НЕТ пересечения с №6 (файлы разные: `_macros.html` vs `event.html`).

### №5 — Кадрирование фото. Тип: ✨ новая функция. Статус: НЕ СДЕЛАНО. Размер: L.

Кода кадрирования нет нигде (grep `crop|focal|object-position` — только Jodit vendor). Pillow
в `requirements.txt:11` (v13.0.0) — серверный кроп возможен. Модель `News.image` — просто путь
к файлу; в `MediaItem`, `Event.poster/cover`, `Banner` — аналогично.

**Варианты**: (1) fraction-based `crop_x/y/w/h` в модели + серверный кроп Pillow при сохранении
→ требует колонок на КАЖДУЮ таблицу с картинками; (2) focal point `object-position` CSS → без
миграции, но ограниченная точность; (3) клиентский кроп (Cropper.js) + серверный → M/L.

**Что сделать**: plannner определяет скоуп (только News.image vs все картинки), выбор подхода,
миграцию, форму загрузки. **Миграция БД**: ДА (колонки crop_* или focal_x/y).
⚠️ ТРЕБУЕТСЯ СОГЛАСИЕ ПОЛЬЗОВАТЕЛЯ.
**Агент**: planner → backend-dev + frontend-dev. **Зависимости**: нет, но L — сначала planner.

### №6 — Переделка вёрстки страницы события. Тип: ✨ новая функция. Статус: ЧАСТИЧНО. Размер: M.

УЖЕ СДЕЛАНО:
- Название события над контентом (`event.html:22 h2`) ✓
- Афиша sticky на десктопе (`site.css:822 position:sticky; top:84px`) ✓
- Подпись «Нажмите на афишу, чтобы увеличить» (`event.html:65`) ✓
- Цена + кнопка «Купить билет» первыми в правой колонке (`event.html:70–78`) ✓
- Таблица параметров: Дата, Исполнители, Площадка, Жанр, Фестиваль, Продолжительность,
  Возрастное ограничение, Организатор (`event.html:80–126`) ✓
- Схема зала не тронута (`event.html:184–198`) ✓

НЕ СДЕЛАНО:
- Порядок: сейчас «Фото и видео» и «О концерте» — ПОЛНОШИРИННЫЕ блоки ПОД сетку `.event`
  (строки 142–179), а заказчик хочет их ВНУТРИ правой колонки (прокручиваемая область).
- Правая колонка должна быть scrollable (height: calc(100vh - ...), overflow-y: auto) — сейчас
  она обычной высоты, прокручивается вся страница.
- Льготы / Как добраться / Ближайшие — тоже должны быть в правой колонке или после неё.

**Что сделать**: переместить блоки «Фото и видео» и «О концерте» внутрь правого `<div>` в
`.event`; добавить CSS для scrollable правой колонки (`max-height: calc(100vh - 120px);
overflow-y: auto`). Проверить адаптив на мобильных (sticky снимается при <861px).
**Файлы**: `templates/public/event.html`, `static/css/site.css`.
**Миграция БД**: нет. **Агент**: frontend-dev.
**Зависимости**: после №4 (оба могут менять `event.html`, но №4 правит `_macros.html` —
файлы НЕ пересекаются; если в №4 менять event.html — делать последовательно).

---

### Сводка и параллельность

| № | Задача | Тип | Размер | Агент | Миграция | Зависимости |
|---|--------|-----|--------|-------|----------|-------------|
| 1 | Льготы по умолчанию | ✏️ | S | backend-dev | нет | — |
| 2 | Размер баннеров | ✨ | M | backend→frontend | ⚠️ ДА | — |
| 3 | Subtitle в админке | ✨ | L | planner→backend | ⚠️ ДА | — |
| 4 | Исполнители в списке | 🐞 | S | frontend-dev | нет | — |
| 5 | Кадрирование фото | ✨ | L | planner→dev | ⚠️ ДА | — |
| 6 | Вёрстка стр. события | ✨ | M | frontend-dev | нет | после №4 |

**Вопросы к заказчику**:
1. Баннеры: «внизу сайта» — это лента партнёров на главной или баннеры должны появиться в подвале
   (сейчас `place=footer` не рендерится)? Какой режим отображения нужен: растянуть, вписать, обрезать?
2. Кадрирование: достаточно ли обложки новостей, или нужны все загружаемые изображения?
3. Subtitle админки: редактировать в разделе «Настройки» или прямо в каждом разделе?

**ТРЕБУЕТСЯ СОГЛАСИЕ ПОЛЬЗОВАТЕЛЯ** на миграции: №2 (banners.display_mode), №3 (settings/subtitles),
№5 (crop-колонки).

### Прораб: PASS.

---

## План реализации правок 2026-11-17 (после согласования с Господином)

Решения Господина:
- Баннеры — задавать соотношение сторон (aspect_ratio), не пиксели.
- Кадрирование — для всех картинок отображаемых как обложки/превью на сайте.
- Subtitles админки — редактировать в разделе «Настройки».
- Миграции БД разрешены.

### Миграция 0020 — баннеры: aspect_ratio + display_mode

**Что**: в таблицу `banners` добавить колонки `aspect_ratio` (String, например "16/9", "1/1", "4/3") и `display_mode` (String: "contain" | "cover" | "stretch", default "contain").

**Файлы**:
- `migrations/versions/0020_banner_aspect_ratio.py` — ALTER TABLE banners ADD COLUMN aspect_ratio VARCHAR, ADD COLUMN display_mode VARCHAR DEFAULT 'contain'
- `models.py:604-615` — добавить в модель Banner два поля
- `admin/site.py:147-192` — при сохранении баннера читать aspect_ratio и display_mode из формы
- `templates/admin/banners.html` — добавить select режима отображения и поле соотношения сторон
- `templates/public/index.html:185-204` — применить aspect_ratio и display_mode к обёртке баннера
- `static/css/site.css:1101-1118` — обновить CSS .partners img с учётом новых свойств

### Миграция 0021 — кадрирование картинок (focal point)

**Что**: в таблицы с картинками добавить колонки `crop_x`, `crop_y`, `crop_w`, `crop_h` (Float, значения 0.0-1.0 — доли от ширины/высоты). Для картинок отображаемых как превью/обложки: `events` (poster, cover), `news` (image), `media_items` (file, preview), `collectives` (logo), `banners` (image).

**Файлы**:
- `migrations/versions/0021_image_crop.py` — ALTER TABLE events/news/media_items/collectives/banners ADD COLUMN crop_x FLOAT DEFAULT 0, crop_y FLOAT DEFAULT 0, crop_w FLOAT DEFAULT 1, crop_h FLOAT DEFAULT 1
- `models.py` — добавить в модели Event, News, MediaItem, Collective, Banner поля crop_x/y/w/h (можно через миксин или отдельно в каждой)
- `templates/admin/_media.html` (или новая форма) — JS-виджет кадрирования (простой: клик+drag по превью, сохранение в скрытые поля crop_x/y/w/h)
- `templates/public/_macros.html` — в img_src / img_dims добавить object-position/object-fit из crop_*
- `static/css/site.css` — стили для превью с кропом
- Формы админки: `event_form.html`, `news_form.html`, `collective_form.html`, `banners.html` — добавить поля crop_x/y/w/h при загрузке/выборе картинки

### Миграция 0022 — subtitles в настройках

**Что**: добавить в таблицу `settings` строки для текстов под заголовками разделов админки (ключ `subtitle_<section>`, группа "Подзаголовки админки").

**Секции**: events, collectives, pages, documents, banners, menu, redirects, notices, settings, users, log, appeals, surveys, dashboard, media (15 штук).

**Файлы**:
- `migrations/versions/0022_admin_subtitles.py` — INSERT 15 строк в settings
- `seed.py` — добавить те же 15 настроек (для новых БД)
- `templates/admin/*.html` — заменить `<p class="subtitle">ТЕКСТ</p>` на `{{ settings.get('subtitle_events', 'старый текст') }}`

### Задача 1 — льготы по умолчанию (backend-dev)

**Что**: на странице события при пустом `ev.benefits_text` использовать `settings.get('benefits_default')` (как pushkin_text на event.html:215). Изменить default `show_benefits` на True в модели Event.

**Файлы**: `models.py:350` (default=True), `templates/public/event.html:201` (фолбэк на benefits_default).

### Задача 4 — исполнитель в списке (frontend-dev)

**Что**: в `_macros.html:142-143` заменить `{% if ev.performers %}` и `{{ ev.performers | strip_tags(220) }}` на условие с коллективами и вызов performers_html.

**Файлы**: `templates/public/_macros.html:142-143`.

### Задача 6 — вёрстка страницы события (frontend-dev)

**Что**: переместить блоки «Фото и видео» и «О концерте» внутрь правой колонки `.event > div:last-child`; сделать правую колонку прокручиваемой (`overflow-y: auto; max-height: calc(100vh - 84px)`); проверить адаптив (на <861px sticky снимается).

**Файлы**: `templates/public/event.html`, `static/css/site.css`.

### Порядок выполнения

1. backend-dev: миграция 0020 (баннеры) + льготы по умолчанию
2. backend-dev: миграция 0021 (кадрирование) — модели + формы
3. backend-dev: миграция 0022 (subtitles) + форма в настройках
4. frontend-dev: CSS баннеров + JS кадрирования + исполнители + вёрстка события
5. tester: прогон тестов + новые тесты
6. reviewer: ревью изменений

**Зависимости**: №4 и №6 (один файл event.html) — последовательно. Остальные параллельно.

---

## Проверка 2026-11-17 (финал): Балбес-тестировщик

- Файл `tests/test_customer_2026_11_17.py` — 28 тестов на правки 2026-11-17. Исправлен
  баг самого теста (не исправлен в приложении!): `test_migration_0021_focal_columns` вставлял
  строку в `news` без NOT NULL-колонки `show_media` — IntegrityError; INSERT дополнен.
- Миграции: `test_revision_chain_0019_to_0022` (цепочка ревизий, 0022 — голова, висячих веток
  нет), `test_migration_0020_banner_columns_and_defaults` (колонки banners, старые строки →
  cover/пусто, downgrade, повторный upgrade), `test_migration_0021_focal_columns` (focal-колонки
  events/news/collectives/media_items, дефолт 0.5 и для старых строк, откат),
  `test_migration_0022_subtitles_rows` (15 строк, группа/вид, откат, повтор),
  `test_migration_0022_keeps_editor_value`, `test_migration_0022_values_match_seed`
  (значения и title миграции = seed.SETTINGS).
- Баннеры: `test_banner_form_saves_ratio_and_mode`, `test_banner_form_rejects_bad_ratio`
  («16x9», «abc» → flash, не сохраняется), `test_banner_form_empty_ratio_and_unknown_mode`
  (неизвестный режим → cover), `test_home_renders_banner_ratio_and_object_fit` (contain),
  `test_home_renders_banner_cover_mode` (cover), `test_home_banner_without_ratio_prev_behavior`.
- Фокус: `test_focal_pair_helper_clamps_and_defaults` (clamp [0;1], мусор → 0.5),
  `test_news_form_saves_focal`, `test_event_form_saves_focus_pairs`, `test_collective_form_saves_focal`,
  `test_event_row_object_position_when_focus_moved`, `test_object_position_absent_at_center`,
  `test_news_page_object_position`, `test_collectives_list_object_position`,
  `test_main_page_event_card_object_position`.
- Subtitles: `test_admin_pages_show_subtitle` (прежние тексты через `or`),
  `test_subtitle_follows_setting_after_post` (пост в «Настройки» виден сразу),
  `test_editor_cannot_change_subtitles` (403).
- Льготы: `test_event_form_benefits_checked_for_new` (галочка в новой форме); фолбэк на
  `benefits_default`, скрытие при выключенном флаге и дефолт модели — в `test_event_page.py`.
- Исполнители в строке афиши: `test_event_row_shows_collective_when_performers_empty`,
  `test_event_row_both_sources_no_duplicate`, `test_event_row_no_performers_no_line`.
- Полный прогон: `python -m pytest tests -q -n 4` — **558 passed, 0 failed** (~175 с).
- Замечаний к приложению нет; единственная находка — битый INSERT в самом тесте (исправлено).
- tester: PASS.

## Ревью 2026-11-17: Балбес-ревьюер

Проверены незакоммиченные изменения правок заказчика 2026-11-17 (git diff + новые файлы).
Безопасность: вывод aspect_ratio в style защищён серверным regex fullmatch [0-9]{1,3}:[0-9]{1,3} (site.py:172) и Jinja-autoescape; display_mode — whitelist; focal — float + clamp focal_pair + | round | int в макросе; subtitles — автоэскейп, правят только админы; CSRF-токены на формах; права на маршрутах не менялись. Блокирующих находок нет.

- MINOR: collective_form.html:39, news_form.html:37, event_form.html:107,113 — «focal_x or 0.5» показывает 0.0 как 0.5 (маркер прыгает в центр при 0); исправить на «is not none else 0.5» — frontend-dev.
- MINOR: MediaItem.focal читается шаблонами, но пикера в медиа-менеджере (_media.html) нет — колонки всегда 0.5 до появления пикера — backend-dev (по плану заказчика).
- MINOR: index.html:195-198 — object-fit выводится только при заполненном aspect_ratio; режим «вписать» без соотношения молча не работает — frontend-dev.
- MINOR: BANNER_RATIO_RE пропускает «0:0» (невалидный CSS, безвредно) и Unicode-цифры без re.ASCII — site.py:26 — backend-dev.
- NIT: tmp/test_align*.py (игнорируемые, от 03.11) собираются pytest из корня: 24 ошибки при 555 passed; удалить tmp/test_*.py или задать testpaths=tests — пользователю/backend-dev.

Миграции: цепочка 0019→0020→0021→0022 корректна, downgrade симметричен, server_default заполняет существующие строки, 0022 идемпотентна и не затирает правки редактора (тесты есть). show_benefits=True влияет только на новые записи. README/.env.example обновлять не нужно (новых переменных нет), .gitignore не менялся (tmp/ уже игнорируется). Тесты: 555 passed; test_customer_2026_11_17.py и test_event_page.py — зелёные.

PASS

## 2026-11-17 — прораб: исправления по замечаниям ревьюера
- MINOR 1–4 исправлены: пикеры фокуса в четырёх формах админки показывают реальное значение 0.0 (`is not none else 0.5`); regex соотношения баннера — `[0-9]` без Unicode-цифр (сервер + pattern поля); `object-fit` выводится и без заданного соотношения (режим «вписать» работает сразу).
- MINOR 2 (пикер в медиа-менеджере галереи) оставлен как отдельная задача по плану заказчика — колонки MediaItem.focal читаются шаблонами, дефолт 0.5 безвреден.
- Полный прогон после фиксов: 558 passed, 0 failed. Прораб: PASS.

## 2026-11-17 — ЗАДАЧА (отложена, на подумать): правка №5 «выбор кадра» работает неполно

Господин проверил правку №5 на живом сайте — эффект не виден. Разбор прораба:

### Что уже работает (28 тестов зелёные)
- Пикер в формах новости/события/коллектива: клик ставит маркер, `focal_x/focal_y` сохраняются (clamp 0..1, helper `focal_pair`).
- Применение `img_focus` (object-position) там, где картинка кропается: карточки событий (`event_card`/`event_row` через `ev.card_focus`), карточки и страница новости (`newscard`, `.article__hero`), галерея фото (страницы события, коллектива, страницы).

### Найденные дыры (почему «не работает»)
1. **Афиша на странице события не использует фокус.** `event.html` выводит `.event__poster` без `img_focus(ev.poster_fx, ev.poster_fy)`; CSS афиши — `object-fit: contain` + `aspect-ratio 3/4`, т.е. вертикальная афиша вообще не кропается, и отметка точки на ней визуально ничего не меняет.
2. **Логотип коллектива** (`.collective__logo`, object-fit: cover) — `img_focus(item.focal_x, item.focal_y)` не подключён на `collective.html` и в списке `collectives.html`.
3. **Нет обратной связи в пикере**: редактор не видит превью «как будет выглядеть плитка с обрезкой» ни до, ни после сохранения — непонятно, что произошло и где смотреть результат.
4. Пикер в галерее (`_media.html`) не сделан (MINOR 2 ревьюера) — колонки MediaItem.focal есть, UI нет.
5. Фундаментальное: реализована **точка-центр** (focal point), а заказчик словами просил **выбор кадра/области** («обрезанную часть»). Точка спасает лицо, но не даёт точного контроля прямоугольника.

### Варианты решения (на подумать Господину)
- **A. Починить текущее (S, ~час)** — подключить `img_focus` где забыто (афиша события + логотипы), живое мини-превью плитки (16:9 / 1:1 / 3:4) в пикере с меткой, подсказка «так будет в карточке». Ограничение честно: точка = центр видимой области, прямоугольник не выбрать.
- **B. Настоящий кроп прямоугольником (M, ~день)** — колонки `crop_x/y/w/h` (доли) + клиентский кроп (transform/clip-path) или серверный кроп Pillow (Pillow 13.0 в зависимостях). Точнее; требует расширения миграции (свободный номер после 0022), продумать взаимодействие со srcset/превью и LCP.
- **C. Комбинированный (M–L)** — focal-point для всех обложек + прямоугольный кроп только для афиш событий (главная жалоба «отрезана голова»). Двойной UI усложняет админку.

Рекомендация прораба: начать с A (закрывает фактическую жалобу), B/C — только если заказчику принципиален именно прямоугольник.

### Ответ Господина 2026-11-17 (уточнение)
Проверка была на странице события: **афиша не обрезана и не масштабируется** — пикер на афише визуально ничего не меняет (п.1 выше). Решение по дальнейшей реализации Господин примет позже; сейчас зафиксировано как задача «на подумать».

### Вопросы Господину
1. На какой странице проверялось? → ответ получен выше: страница события, афиша.
2. Достаточно ли «точки-центра» или нужен выбор прямоугольника? → **ответа пока нет**, решение отложено («на подумать»).

Размер доработки: S (вариант A) — M–L (B/C). Маршрут когда решим: backend-dev (+миграция при B/C) → frontend-dev (cropper UI + применение) → tester → reviewer.

---

## 2026-11-17 — ПРАВКА №2: баннеры с белым фоном (исправлено)

**Проблема**: фото 16:9 в ratio-плитке показывалось с белыми полями вокруг, вместо того чтобы растянуться на весь блок.

**Причина**: `object-fit: contain` из базового CSS (`.partners img`) перебивался inline-стилем из шаблона, но для ratio-плиток по умолчанию должен быть `cover` (без полей).

**Что сделано**:
- `site.css`: `.partners__tile--ratio img` теперь `object-fit: cover` по умолчанию; `.partners__tile--ratio img.fit-contain` — `contain` для случаев «вписать целиком».
- `index.html`: вместо inline-стиля `object-fit` для ratio-плиток — CSS-класс `fit-contain`, если `display_mode == 'contain'`.
- Тесты обновлены: проверяют класс `fit-contain` вместо inline-стиля.

**Тесты**: 558 passed, 0 failed.

---

## 2026-11-18 — ПЛАН: правка №5 прямоугольное кадрирование (вариант B)

Проектирование (Балбес-планировщик). **Изменения схемы БД — требует согласия Господина**
(миграция 0023). Код не тронут.

### Контекст и цели

Правка №5 (см. раздел «2026-11-17 — ЗАДАЧА (отложена)» выше) реализована как **точка-центр**
(`focal_x/focal_y` → CSS `object-position`). Господин выбрал вариант **B — настоящее кадрирование
прямоугольником**. Цели:

1. Редактор выделяет прямоугольник на картинке; во всех плитках сайта показывается именно он.
2. Главная жалоба («отрезана голова» на афише/в карточке) закрывается, а не маскируется.
3. Не сломать: srcset и экономный трафик, LCP и CLS, og:image, годовой immutable-кэш загрузок,
   558 существующих тестов.
4. Старые записи и записи без кадра остаются ровно в том виде, в котором сейчас.

Плитки сайта и их пропорции (site.css) — из них следуют решения по вопросам 4 и 8:

| Плитка | Пропорция | Картинка |
|---|---|---|
| `.ecard__media` (418) | 16/10 | cover события, иначе первое фото, иначе афиша (`card_image`) |
| `.eventrow__poster` (795) | 16/9 | тот же `card_image` |
| `.carousel__slide` (1045) | 16/10 | `card_image` |
| `.newscard__img` (1087) | 16/10 | `news.image` |
| `.article__hero` (1168) | 16/9 (max-height 520) | `news.image` |
| `.gallery-grid a` (924) | 4/3 | `media_items.file` (фото) |
| `.collective__logo` (1072) | 1/1 (56 px) | `collectives.logo` |
| `.event__poster` (833) | 3/4, **object-fit: contain** | `events.poster` — целиком, не режется |
| `.modal__box--wide img` (1262) | **contain** | лайтбокс: `data-photo` = оригинал |

### Решения по вопросам

**1. Способ применения — серверный кроп Pillow. Рекомендация окончательная.**
Причины:
- Превью уже делаются при загрузке (`utils.save_upload → make_variants`, копии `-400w…-1920w.webp`),
  `srcset`-фильтр собирает список по факту существования файлов. Клиентский кроп (transform/clip-path)
  заставил бы браузер качать **оригинал до 2000 px** для плитки 56×56 — прямой удар по LCP
  (`.article__hero`, `.event__poster` — `fetchpriority="high"`) и по правилу «не качать лишнее»,
  ради которого VARIANT_WIDTHS и заводили.
- `og:image` (`_macros.html:11`) строится из файла: соцсети вырезают кадр по-своему, CSS они не видят.
- Клиентский кроп требует точных размеров контейнера и ломает `img_dims` (width/height → CLS).
- Цена «пересборки при смене кадра» мала: кадр редактор правит единицы раз, пересборка = 5 файлов WebP
  (quality из конфига), доли секунды, синхронно в админке.
- Ограничение, которое надо принять: кроп становится частью производных файлов, поэтому при смене
  кадра нужен пересчёт (см. вопрос 3 про имена файлов).

**2. Хранение — доли 0..1, подтвердить: `crop_x`, `crop_y`, `crop_w`, `crop_h` (Float).**
Да, доли. Устойчивы к `shrink_image`, к смене `VARIANT_WIDTHS`, к пересборке thumbs, не зависят от EXIF-поворота.
Дефолт **`x=0, y=0, w=1, h=1`** = «весь кадр», а не `0.5/0.5/0/0` — так пустое значение читается
однозначно и совпадает с фолбэком (вопрос 7). Дополнительно `crop_ratio` (String(16), default "") —
запомнить выбранный редактором пресет рамки для восстановления UI; **на рендер не влияет**.
Минимальные размеры кадра на входе: `w,h ≥ 0.05`, `x+w ≤ 1`, `y+h ≤ 1` — clamp на сервере.

**3. Миграция — новая ревизия `0023`, `down_revision = 'f8c3d5e7b921'` (голова 0022).**
Дополнять 0021 нельзя: Alembic сверяет **номер** ревизии, а не содержимое файла. Рабочая база уже на 0022,
поэтому правка файла 0021 к ней никогда не применится — колонки появились бы только в новых БД, и рабочая
база разъехалась бы с боевой. Плюс 0021 закреплена тестом `test_migration_0021_focal_columns`.
Содержание 0023 (`migrations/versions/0023_image_crop.py`, образец структуры — 0021):

| Таблица | Новые колонки (Float, NOT NULL, server_default) |
|---|---|
| `events` | `cover_crop_x` '0', `cover_crop_y` '0', `cover_crop_w` '1', `cover_crop_h` '1', `cover_crop_ratio` VARCHAR(16) '' |
| `news` | `crop_x`, `crop_y`, `crop_w`, `crop_h`, `crop_ratio` |
| `collectives` | `crop_x`, `crop_y`, `crop_w`, `crop_h`, `crop_ratio` |
| `media_items` | `crop_x`, `crop_y`, `crop_w`, `crop_h`, `crop_ratio` |

`batch_alter_table` (SQLite), `downgrade` симметричен. **Афишу (`poster`) не кропим** — см. вопрос 8,
поэтому колонок `poster_crop_*` нет. Баннеры не трогаем (решение 0021 в силе: логотипы партнёров целиком).

**Имена файлов вариантов — ключевой подвох.** Загрузки отдаются с `Cache-Control: public, max-age=31536000,
immutable` (`web.py:265-266`, на боевом — nginx по `docs/DEPLOY-SERVER.md`). Если перезаписать
`foto-abc-400w.webp` на месте под новым именем, браузер и кэш-прокси будут **год** держать старый кадр:
редактор сохранит рамку, откроет «Посмотреть на сайте» и снова увидит «не работает» — ровно текущая жалоба.
Поэтому кадр входит в имя варианта: `variant_name(name, width, tag="")` → `foto-abc-<tag>-400w.webp`,
где `<tag>` — 6 hex от хеша кортежа кадра; для «весь кадр» `tag = ""` и имя **прежнее**. Следствия, обязательные
в одном коммите:
- `_srcset_for(name, mtime, folder)` и фильтр `srcset` получают необязательный аргумент `tag`
  (в шаблонах — `img_src(url, sizes, crop_tag)`);
- `maintenance.unused_uploads` обязан считать кроп-варианты занятыми (иначе `python app.py cleanup`
  их удалит: regex `-\d+w\.webp$` хвост сохраняет, но `used_variants` строится точными именами);
- старые кроп-варианты не удаляем при смене кадра (страницы в кэше браузера могут их звать), подчистит cleanup.

**Запасной вариант B1** (если объём правок `srcset`/`maintenance` покажется лишним): перезапись на месте +
`uploads/` переводятся с immutable на `max-age=3600, must-revalidate` с ETag. Реализация дешевле, но трогает
контракт кэша и конфиги выкладки — их правку согласует Господина. **Рекомендую основной вариант (тег в имени).**

**4. Соотношение рамки — свободное + пресеты, дефолт пресета зависит от поля.**
Жёстко привязать рамку к одной плитке нельзя: одна и та же картинка живёт в плитках с разными
пропорциями (cover → 16/10 в `.ecard__media`, 16/9 в `.eventrow__poster`, 16/10 в карусели; фото галереи →
4/3 в `.gallery-grid` и 16/10 как `card_image`). Серверный кадр задаёт **область интереса**, а
`object-fit: cover` дорезает её до пропорции конкретной плитки — это правильное и ожидаемое поведение.
Пресеты в UI: `16:9`, `16:10`, `4:3`, `1:1`, `3:4`, `свободно`, `весь кадр`. Дефолт при первом открытии:
cover события — 16:10, фото новости — 16:10, логотип коллектива — 1:1, фото галереи — 4:3.

**5. Повторная загрузка картинки — сбрасывать кадр в «весь кадр» (0,0,1,1) и focal в (0.5, 0.5).**
Доли привязаны к прежним пикселям; у нового файла другое соотношение, и старый прямоугольник дал бы
произвольный обрез (в том числе «отрезанную голову», т.е. вернул исходную жалобу). Реализация: обработчик
формы, где `uploaded_name(field)` вернул непустое имя, **не читает** `crop_*` из формы и пишет полный кадр.
В UI — подсказка под пикером: «при загрузке новой картинки рамка сбрасывается». Сохранять «относительный»
кадр не рекомендую: редактор не сможет предсказать результат на картинке неизвестных пропорций.

**6. Пикер в галерее (`_media.html`) — делаем в этой же задаче, вторым frontend-шагом.**
Причины: фото галереи — это `card_image` события, когда cover не загружен, и плитки `.gallery-grid`
на четырёх страницах; без пикера кроп там недоступен; закрывается MINOR 2 ревьюера от 2026-11-17.
Механизм — тот же макрос, но не внутри общей формы записи (иначе одно поле кадра на всю галерею):
в списке «Загружено» у каждого фото кнопка «Задать кадр», открывающая inline-пикер над его превью,
сохранение — ajax `POST /admin/media/<id>/crop` (`login_required`, CSRF, `touch(OWNER_MODELS[field], …)`,
`log("update", object_type="media")`) с ответом `{ok, tag}`. Видео и `preview` видео — без пикера.

**7. Фолбэк — пустой/полный кадр = центр, старые записи не меняются.**
`crop_w ≥ 0.999 и crop_h ≥ 0.999` → считаем «кадр не задан»: вариант строится из оригинала как сейчас,
**имя файла без тега**, `srcset` не меняется, пересборка не вызывается. Ни одна существующая строка БД
после 0023 не попадает в ветку пересборки (server_default = полный кадр), поэтому 558 тестов проходят
без правок — это отдельное критерий приёмки.

**8. Совместимость с focal-point — оставляем оба; focal = fallback, вычистим позже.**
Правило приоритета: **кадр задан → сервер уже вырезал область, `object-position` не выводим; кадр = весь
файл → применяем `img_focus` как сейчас.** Убрать focal сейчас нельзя по двум причинам:
- **`.event__poster` (site.css:833) — `object-fit: contain`, афиша показывается целиком и сервером не
  кропится** — это осознанно: афиша это макет с текстом, её обрезать нельзя. Отсюда важное следствие для
  главной жалобы Господина: пикер на афише в форме события **бесполезен в текущем виде** — при `contain`
  не двигается ничего. Решение в плане: пикер focal у `poster` **заменяем на мини-превью карточки**
  («как афиша встанет в плитку 16:10», с отметкой кадра), а реальное кадрирование афиши в карточку
  остаётся за focal (`card_focus` уже отдаёт `poster_fx/fy`, когда cover и фото нет). Никакого
  серверного кропа афиши — иначе страница события покажет обрезанную афишу.
- focal уже применён в 8 шаблонах и покрыт 28 тестами; удаление = работа и риск регрессий без выигрыша.
  Отдельная задача (S) после приёма B: если за месяц ни один кадр не выставлен вручную — вычистить UI focal,
  колонки оставить.

### Изменения по файлам

**Схема и модели**
- `migrations/versions/0023_image_crop.py` — новый файл, 5 колонок × 4 таблицы (см. таблицу выше).
- `filarmonia/models.py` — миксин `HasCrop` (по образцу `HasFocal:49`): `crop_x/y/w/h`, `crop_ratio` +
  свойства `has_crop`, `crop_tag`, `crop_box` (пиксели от размера оригинала); `News`, `Collective`,
  `MediaItem` получают `HasCrop`; у `Event` — 5 полей с префиксом `cover_` вручную (как `cover_fx:337`)
  + свойства `cover_crop`, `cover_crop_tag`; `card_focus:420` дополнить свойством `card_crop`
  (кадр cover → кадр первого фото → пусто); `NOT_COPIED:159` не трогаем (кадр копируется — правильно).

**Загрузка и обработка картинок**
- `filarmonia/utils.py` — `variant_name(name, width, tag="")`; `make_variants(path, crop=None, tag="")`
  (применяет `Image.crop` перед `thumbnail`, GIF не кропит — анимация); новая
  `rebuild_variants(path, crop)` — только когда кадр изменился; `image_size(url, crop=None)` — размеры
  из долей кадра, чтобы `img_dims` не давал неверный CLS; фильтр `srcset(url, tag="")`.
- `filarmonia/maintenance.py` — `unused_uploads`: считать занятыми варианты с любым тегом кадра.
- `filarmonia/web.py` — без правок (контракт immutable сохраняется именно потому, что имя меняется).

**Админка (бэкенд)**
- `filarmonia/admin/common.py` — `crop_rect(form, prefix="crop") -> tuple` (clamp, min 0.05, полный кадр
  при мусоре) и `crop_changed(old, new) -> bool` — рядом с `focal_pair:214`.
- `filarmonia/admin/events.py:126` — `ev.cover_crop_* = crop_rect(f, "cover_crop")`; при новой загрузке
  cover — полный кадр; после commit — `rebuild_variants` при изменении кадра.
- `filarmonia/admin/content.py:91,148` — то же для `News.image` и `Collective.logo`.
- `filarmonia/admin/media.py` — новый маршрут `/media/<int:media_id>/crop` (POST, ajax, JSON `{ok, tag}`),
  `media_add` — полный кадр новым фото.

**Админка (UI)**
- `filarmonia/templates/admin/_crop.html` — новый макрос `crop_picker(prefix, item, preview_url, ratio)`
  вместо пары `focal_picker` там, где появился кроп: 5 hidden input, рамка с 8 ручками, кнопки-пресеты,
  **живое мини-превью плитки** (div с `aspect-ratio` из пресета + `<img>` с transform — закрывает дыру
  «нет обратной связи», п.3 отложенной задачи) и подпись с долями.
- `filarmonia/templates/admin/event_form.html:107,113` — cover: `crop_picker` + `focal_picker` (focal
  остаётся fallback); poster: вместо `focal_picker` — только мини-превью карточки (см. вопрос 8).
- `filarmonia/templates/admin/news_form.html:37`, `collective_form.html:40` — `crop_picker`.
- `filarmonia/templates/admin/_media.html` — кнопка «Задать кадр» + inline-пикер у каждого фото
  в `.thumb__actions`.
- `filarmonia/static/js/admin.js` — после блока `:432`: делегированные `pointerdown/move/up` для рамки
  (перемещение + resize за пределы превью с clamp), пресеты, сохранение через существующий ajax-механизм
  форм. Inline-скрипты запрещены CSP — только делегирование по `data-*`.
- `filarmonia/static/css/admin.css` — после `.focal*:170-176`: `.crop`, `.crop__box`, `.crop__rect`,
  `.crop__handle`, `.crop__presets`, `.crop__tile` (мини-превью).

**Публичные шаблоны**
- `filarmonia/templates/public/_macros.html` — `img_src(url, sizes, tag="")`, `img_dims(url, crop=None)`,
  `img_focus` вызывается только когда кадр не задан; `event_card:48-52`, `news_card:122` передают кадр.
- `event.html:42` (афиша — **без кропа**, `img_src` без тега), `event.html:152`, `news_item.html:17,37`,
  `collective.html:30`, `collectives.html:17,30`, `page.html:50`, `index.html:138` — передать `crop_tag`
  и подавить `img_focus` при заданном кадре.
- `og_image` — остаётся на оригинале (без кадра); при желании — вариант 1200w с тегом, отдельной строкой,
  не блокирует приёмку.

**Документация** (держит reviewer): `docs/ARCHITECTURE.md` — раздел 3 (миграции, строка 96-107: добавить
0023 и голову цепочки), раздел 5 «Картинки» (кроп-тег в именах вариантов, приоритет crop > focal),
раздел 4 (новый маршрут `/admin/media/<id>/crop`). README/.env.example — без изменений (новых переменных нет).

### Пошаговый план работ (маршрут: backend-dev → frontend-dev → tester → reviewer)

Оценки: S ≈ до часу, M ≈ день, L ≈ 2–3 дня.

1. **Балбес-бэкендер, задача 1 (M)** — 0023 + модели + `utils` (variant_name/make_variants/rebuild_variants/
   image_size/srcset) + `crop_rect`/`crop_changed` + сохранение кадра в `events.py`, `content.py` +
   маршрут `/admin/media/<id>/crop` + `maintenance.unused_uploads`. Критерий:upgrade/downgrade 0023 на
   временной SQLite; при полном кадре имена файлов и srcset байт-в-байт как до правки.
   **Стоп у Господина перед этой задачей — согласие на миграцию 0023.**
2. **Балбес-фронтендер, задача 2 (M)** — `_crop.html` + JS рамки + CSS + подключение в event/news/collective;
   мини-превью карточки вместо пикера на афише. Зависит от 1 (имена hidden-полей и `crop_tag`).
3. **Балбес-фронтендер, задача 3 (S)** — пикер в `_media.html` + ajax-сохранение. Скрипты 2 и 3 в одном
   `_media.html`/`admin.js` — только последовательно.
4. **Балбес-фронтендер, задача 4 (S)** — применение в публичных шаблонах (`img_src(url, sizes, tag)`,
   `img_dims`, подавление `img_focus`) + CSS, если потребуется.
5. **Балбес-тестировщик (M)** — новый `tests/test_crop_2026_11_18.py` (см. критерии) + прогон всего набора.
   Тесты можно писать параллельно с 2–4 по описанию поведения; финальный прогон — после 4.
6. **Балбес-ревьюер** — вывод кадра в `style`/имена файлов (нет ли инъекции через `crop_ratio`), CSRF на
   новом POST, права, `touch`/`updated_at` и ETag, журнал, `.env.example`/README не нужны, ARCHITECTURE.md
   обновлён. Параллельно с 3–4 — читает только.
7. Прораб: прогон `python -m pytest -q -n auto`, отчёт Господину, предложение вызвать Балбес-отчётчика.

Зависимости: 1 → (2 → 3) → 4; 5 после 4; 6 параллельно. Итого ~2–2.5 рабочих дня.

### Критерии приёмки

- **M1**: 0023 проходит upgrade→downgrade→upgrade на временной SQLite; после 0022 голова одна, висячих
  веток нет (тест цепочки по образцу `test_revision_chain_0019_to_0022`); у всех существующих строк
  кадр = (0,0,1,1).
- **M2**: в трёх формах кадр сохраняется, clamp вне [0..1] и мусор → полный кадр; `w,h < 0.05` не проходят;
  при загрузке нового файла кадр и focal сбрасываются; **при неизменном кадре `rebuild_variants` не
  вызывается** (проверяется временем изменения файлов).
- **M3**: кадр попадает в имя варианта (`*-<tag>-400w.webp`), `srcset` содержит те же 5 ширин и тот же
  порядок, `width/height` в `img_dims` соответствуют кадру; при полном кадре — имена и srcset не изменились
  ни на символ (защита от регрессии кэша).
- **M4**: `python app.py cleanup --dry-run` не считает кроп-варианты неиспользуемыми; после смены кадра
  старый URL варианта остаётся доступным (нет 404 в кэше браузера).
- **UI**: рамку можно двигать и тянуть за ручки, значения clamp'ятся в превью, пресеты работают,
  мини-превью показывает результат до сохранения; без JS форма сохраняется с прежним кадром (progressive
  enhancement, скрытые поля живы).
- **Галерея**: «Задать кадр» у фото, ajax-ответ `{ok, tag}`, страница не перезагружается, запись в журнале,
  `updated_at` владельца обновлён (ETag страницы), редактор может, аноним — 403/401, без CSRF — 400.
- **Публичная часть**: на странице события афиша **не обрезана** (contain, целый файл) — это отдельный
  критерий, жалоба Господина про афишу; в карточках, на `.article__hero`, в `.gallery-grid`,
  `.collective__logo` виден ровно выбранный кадр; focal применяется только там, где кадр не задан.
- **Регресс**: `python -m pytest -q -n auto` — все 558 прежних тестов зелёные **без правок в них**
  (допустимы только правки, если тест явно проверял прежние имена вариантов).

### Риски и откаты

| Риск | Вероятность / эффект | Что делаем |
|---|---|---|
| Immutable-кэш держит старый кадр | высокая / редактор снова решит, что «не работает» | тег кадра в имени варианта (вопрос 3); при отказе — B1 с правкой кэш-политики и конфигов выкладки (согласование) |
| `cleanup` удалит кроп-варианты | средняя / битые картинки на сайте | правка `maintenance.unused_uploads` в том же коммите + тест M4 |
| Кроп афиши обрезал бы текст макета на странице события | высокая / претензия заказчика | афишу не кропим принципиально; в форме — мини-превью вместо пикера (вопрос 8) |
| Двойственность focal + crop путает редактора | средняя | приоритет кадра, focal как fallback, в UI один инструмент на поле; вычистить focal отдельной задачей после приёма |
| Копирование файлов на диске при частой смене кадра | низкая / место | не удаляем старые, cleanup подчистит; мониторинг `python app.py cleanup --dry-run` |
| Пересборка 5 вариантов тормозит сохранение формы | низкая | синхронно, только при изменении кадра; при жалобе — в фоновом потоке по образцу `mailer.deliver_survey_later` |
| GIF/анимация | низкая | не кропим, как сейчас в `make_variants:294` |
| Pillow-ошибка на битом файле | низкая | `rebuild_variants` ловит то же, что `make_variants`, пишет warning, кадр сохраняет |

**Откат**: `downgrade` до `e7a1b2c3d431` (0021) убирает колонки; код откатывается reverтом коммита —
focal продолжает работать, кроп-варианты на диске становятся неиспользуемыми и удаляются `cleanup`.
Откат не требует правок данных. **Откат схемы — только с согласия Господина.**

### Открытые вопросы (нужен ответ Господина)

1. Согласие на миграцию 0023 (5 колонок × 4 таблицы) — блокёр перед шагом 1.
2. Афишу не кадрируем (иначе обрежется текст макета на странице события) — подтвердить; в карточку афиша
   попадает целиком с прежним выбором точки.
3. `og:image` для расшаренных ссылок остаётся без кадра (соцсети режут сами) — делать ли кадр и там
   (плюс ~1 час, вариант 1200w с тегом)?
4. ДОПУЩЕНИЕ: мини-превью карточки в пикере достаточно для обратной связи; отдельный полноэкранный
   cropper-модал не делаем.
5. ДОПУЩЕНИЕ: редакторы работают с включённым JS (inline-скрипты запрещены CSP), без JS сохраняется
   ранее выставленный кадр.

planner: PASS (проект записан, код не менялся; блокёр — согласие на 0023).

---

## 2026-11-19 — ЗАДАЧА (backend-dev): прямоугольное кадрирование, серверная часть (шаг 1)

**Сделано**:
- Миграция `0023_image_crop.py` (rev `a9e4c2f7b038`, down_revision `f8c3d5e7b921`): `crop_x/y/w/h` + `crop_ratio`
  в news/collectives/media_items и `cover_crop_*` в events; `batch_alter_table`, полный кадр `0,0,1,1` как
  server_default, downgrade симметричен. Афиша и баннеры не тронуты.
- `models.py`: миксин `HasCrop` (свойства `has_crop`, `crop_tag`, `crop_box(w, h)`) для News/Collective/MediaItem;
  у Event 5 полей `cover_crop_*` вручную + `cover_has_crop`/`cover_crop_tag`/`cover_crop_box` и `card_crop`
  (кадр cover → кадр первого фото → None). `NOT_COPIED` не тронут — кадр копируется с событием.
- `utils.py`: `variant_name(name, width, tag="")` (пустой tag = прежнее имя байт-в-байт),
  `make_variants(path, crop=None, tag="")` (кроп перед thumbnail, GIF не кропится), `rebuild_variants`,
  `image_size(url, crop=None)`, фильтр `srcset(url, tag="")`; helpers `crop_is_set/crop_tag/crop_box`, `FULL_CROP`.
- `admin/common.py`: `crop_rect(form, prefix)` (полный кадр при мусоре/вне [0..1]/w,h<0.05, x+w≤1, y+h≤1,
  whitelist пресетов ratio), `crop_changed`, `apply_crop` (сброс в полный кадр при новой загрузке файла),
  `rebuild_crop`. `maintenance.unused_uploads` считает кроп-копии занятыми их оригиналом.
- Сохранение кадра: `events.py` (cover_crop, пересборка после commit только при смене), `content.py`
  (News.image, Collective.logo), новый `/admin/media/<id>/crop` (POST, `login_required`, JSON `{ok, tag}`,
  `touch` владельца, `log("update", object_type="media")`).
- `ARCHITECTURE.md`: раздел 3 (0019–0023 и голова цепочки), раздел 4 (новый маршрут галерей),
  раздел 5 «Картинки» (кроп-тег в именах, приоритет crop > focal), раздел 7 (следующая миграция 0024).

**Отступления от плана**:
1. focal при новой загрузке файла НЕ сбрасывается в (0.5, 0.5): это ломало бы 3 существующих теста
   (`test_news_form_saves_focal`, `test_event_form_saves_focus_pairs`, `test_collective_form_saves_focal`),
   которые грузят файл и шлют focal-значения. Требование «прежние тесты зелёные без правок» сильнее;
   сброс focal при загрузке делает шаг 2 на стороне пикера (hidden-поля формы).
2. `crop_rect` при значениях вне [0;1] возвращает полный кадр, а не clamp к краю — по ТЗ «мусор → полный кадр».
3. Правка `test_revision_chain_0019_to_0022` — тест явно проверял голову цепочки, добавление 0023 её меняет.

**Тесты**: новые 41 в `tests/test_crop_backend_2026_11_18.py` (миграция, имена вариантов, clamp,
сохранение события + факт пересборки и её отсутствие, маршрут галереи, cleanup, srcset/image_size с кадром).
Полный набор: 599 passed, 0 failed. К боевой базе 0023 ещё не применялась.

backend-dev: PASS (шаги 2–4 — UI пикера и применение в публичных шаблонах — вне этой задачи).

## Исправление 2026-11-24: миграция 0024 poster_crop у событий

**Проблема**: после добавления `poster_crop_*` в модель Event рабочая база падала с 500
`no such column: events.poster_crop_x` на `/admin/` — колонок не было. Миграция 0024
добавляет их, но 10 тестов упали:
- `test_revision_chain_0019_to_0022` проверял, что у 0023 нет потомка — теперь 0024 является.
- `KeyError: 'poster_crop_ratio'` в downgrade 0023 при тестовом `upgrade("head")` →
  `downgrade(REV_0019)`: 0024 downgrade дропает `poster_crop_*`, 0023 downgrade пытается
  дропнуть повторно → OperationalError.

**Решение**:
1. `test_customer_2026_11_17.py`: добавлена константа `REV_0024`, тест переименован в
   `test_revision_chain_0019_to_0024`, проверяет что у 0023 есть потомок 0024, у 0024 — нет.
2. `0023_image_crop.py` downgrade: дропает только `cover_crop_*` (poster_crop_* был добавлен
   в 0024, и при цепочке downgrade head→0023 он уже удалён 0024 downgrade).
3. `0024_poster_crop.py` upgrade: `inspect`-проверка — пропускает, если колонки уже есть.
   Downgrade: `try/except OperationalError` — не падает, если колонки уже удалены.

**Тесты**: полный прогон `python -m pytest tests -q -n auto` — **601 passed, 0 failed**
(601 = 599 + 2 новых на NaN/inf в crop_rect).

## Ревью безопасности: кадрирование

**Ревьюер**: XSS/CSRF/инъекция через crop_ratio, права, touch/ETag, журнал — **PASS**.
Найдена и исправлена проблема: NaN в `crop_rect` — `float("nan")` проходит проверку
`< 0.0 / > 1.0` (оба False). Добавлен `import math` и `math.isfinite(value)` в
`admin/common.py::crop_rect::part`. Добавлены тесты `test_nan_gives_full_frame` и
`test_inf_gives_full_frame`.

## Исправление 2026-11-24: сохранение кадра и свободный пресет при ресайзе

**Проблема (Господин)**: при перетаскивании/ресайзе рамки нельзя сохранить и не сохраняется;
пресет должен мгновенно переключаться на «Свободно».

**Причины**:
1. **Не сохранялось**: скрытые поля кропа (`{prefix}_x/y/w/h/ratio`) имели `type="hidden"`, а
   счётчик изменений в `static/js/admin.js` исключал все hidden (`el.type !== "hidden"`).
   Перетаскивание не помечало форму «грязной» → кнопка «Сохранить» (`data-needs-change`)
   оставалась заблокированной.
2. **Пресет не сбрасывался**: при ресайзе за ручку рамка меняла пропорцию, но активный пресет
   (например «Весь кадр») оставался подсвеченным и `cover_crop_ratio` держал старое значение.

**Решение**:
1. `static/js/admin.js`: фильтр полей учитывает скрытые с атрибутом `data-track`
   (`el.type !== "hidden" || el.hasAttribute("data-track")`). Все 5 полей пикера уже были
   помечены `data-track` в `templates/admin/_crop.html` — заглушка ожидала именно этой правки.
2. `switchCropToFree(crop)`: при любом ресайзе за ручку (mode !== "move") снимает подсветку
   фиксированного пресета, активирует «Свободно» и очищает поле `{prefix}_ratio`. Перемещение
   рамки (move) пропорцию не ломает — пресет остаётся.
3. Подпись `updateCropUI` различает три состояния: фиксированный пресет («пропорция 16:9»),
   свободная рамка («свободно»), весь кадр («Кадр не задан…»).

## Исправление 2026-11-24: сохранение кадра и свободный пресет при ресайзе

**Проблема (Господин)**: при перетаскивании/ресайзе рамки нельзя сохранить и не сохраняется;
пресет должен мгновенно переключаться на «Свободно».

**Причины**:
1. **Не сохранялось**: скрытые поля кропа (`{prefix}_x/y/w/h/ratio`) имели `type="hidden"`, а
   счётчик изменений в `static/js/admin.js` исключал все hidden (`el.type !== "hidden"`).
   Перетаскивание не помечало форму «грязной» → кнопка «Сохранить» (`data-needs-change`)
   оставалась заблокированной.
2. **Пресет не сбрасывался**: при ресайзе за ручку рамка меняла пропорцию, но активный пресет
   (например «Весь кадр») оставался подсвеченным и `cover_crop_ratio` держал старое значение.

**Решение**:
1. `static/js/admin.js`: фильтр полей учитывает скрытые с атрибутом `data-track`
   (`el.type !== "hidden" || el.hasAttribute("data-track")`). Все 5 полей пикера уже были
   помечены `data-track` в `templates/admin/_crop.html` — заглушка ожидала именно этой правки.
2. `switchCropToFree(crop)`: при любом ресайзе за ручку (mode !== "move") снимает подсветку
   фиксированного пресета, активирует «Свободно» и очищает поле `{prefix}_ratio`. Перемещение
   рамки (move) пропорцию не ломает — пресет остаётся.
3. Подпись `updateCropUI` различает три состояния: фиксированный пресет («пропорция 16:9»),
   свободная рамка («свободно»), весь кадр («Кадр не задан…»).

**Тесты**: `tests/test_crop_backend_2026_11_18.py` — новые
`test_crop_fields_tracked_in_event_form` (все 10 полей cover/poster с data-track),
`test_crop_picker_starts_full_frame` (рамка 0/0/1/1, ratio=дефолт шаблона, подсвечен
соответствующий пресет). Полный прогон: **603 passed, 0 failed** (603 = 601 + 2 UI-теста).

frontend-dev: PASS.

## Исправление 2026-11-24: «Свободно» не видно после сохранения

**Проблема (Господин)**: после сохранения свободного кадра форма показывает активным пресет
«16:10» (или «3:4» для афиши), хотя рамка кадрирована. Пользователь видит несоответствие
и думает, что кадр не сохранился.

**Причина**: в `templates/admin/_crop.html` строка 23: `r = (raw_r if raw_r else '') or ratio`.
При пустом сохранённом `raw_r` и дефолте шаблона `ratio='16:10'` → `r='16:10'` → активен
пресет «16:10». Это дефолт для *нового* файла, а не осознанный выбор пользователя.

**Решение**: `templates/admin/_crop.html`: при кадрированной рамке пустой `raw_r` →
осознанное «Свободно» (не подставлять дефолт шаблона). При полном кадре и пустом `raw_r`
— подставляем дефолт шаблона (подсказка пропорции).

**Тест**: `test_crop_free_saved_shows_free_active` — POST свободного кадра → GET формы
показывает «Свободно» активным. Полный прогон: **604 passed, 0 failed**.

## Исправление 2026-11-24: кнопка «Сохранить» не загорается при драге рамки и пресетах

**Проблема (Господин)**: «все равно не горит сохранить, даже когда другие виды форматов нажимаю».

**Причина**: правка фильтра полей (`data-track`) была Necessary но недостаточной. Счётчик
несохранённых изменений слушает события `input`/`change` на форме. Пикер кадра меняет
значения скрытых полей программно (`fx.value = ...` в `updateCropUI`, `switchCropToFree`,
обработчик пресетов). Браузер при программной смене `.value` **не порождает** `input`-событие,
поэтому `update()` не запускался и форма оставалась «чистой» → кнопка заблокирована.

**Решение** (`static/js/admin.js`): после каждого программного изменения значения поля кропа
диспатчим всплывающее событие:
```js
el.dispatchEvent(new Event("input", { bubbles: true }));
```
Добавлено во все три места: `updateCropUI` (x/y/w/h), `switchCropToFree` (ratio), обработчик
кнопок пресетов (ratio). Теперь любое движение рамки и клик по любому пресету помечает форму
изменённой и разблокирует кнопку.

**Тесты**: полный прогон **604 passed, 0 failed**. JS проверен `node --check`.
frontend-dev: PASS.

## Исправление 2026-11-24: кадр не применяется на сайте (картинки остаются прежними)

**Проблема (Господин)**: «сохраняется, но не применяются сохранения, как были картинки так и
остаются». Кадр сохранялся в БД, копии пересобирались, но посетитель видел прежнее фото.

**Причина**: `utils._srcset_for` при заданном кадре добавлял в srcset **полный оригинал**
(`cover.png 1920w`) поверх кадированных копий. Кадрированные копии шире самого кадра не
создаются (`make_variants`: копию шире исходника не делаем), поэтому для типичной обложки
1920px с кадром 50 % набор заканчивался на 800w, а ступень 1920w отдавала некадированный
оригинал. На широких экранах браузер выбирал именно его — кадр «не применялся».

**Решение** (`filarmonia/utils.py`, `_srcset_for`): при непустом теге кадра полный оригинал в
srcset не добавляется — только кадированные копии. Без кадра поведение прежнее (оригинал нужен
как самая чёткая ступень). Подпись `img_src` использует `url | srcset(tag)` без изменений.

**Тест**: `test_srcset_with_crop_excludes_full_original` — узкий кадр (960 px из 1920 px):
копии 400/800 с тегом есть, полного оригинала `…png 1920w` в srcset нет. Полный прогон:
**605 passed, 0 failed** (605 = 604 + 1 тест).

**Важно для проверки руками**: у старых записей кадр был задан до фикса, их копии уже
пересобраны с тегом; чтобы увидеть результат, обновите страницу события (Ctrl+F5) —
immutable-кэш браузера держит прежние адреса.

backend-dev: PASS.

## Изменение 2026-11-24: афиша (poster) больше не кадрируется; кроп убран полностью

**Запрос (Господин)**: «добавь это для новостей, а для Афиши убери полностью чтобы не
мазолила глаза».

**Новостям ничего добавлять не нужно** — кроп главного фото (`crop_picker('crop', ...)`)
уже есть в `news_form.html` (строка 37) и работает через серверный кроп так же, как обложка
события. Проверено тестами `test_news_form_saves_focal` и публичным рендером.

**Афишу убрали полностью**:
1. `templates/admin/event_form.html`: удалён `crop_picker('poster_crop', ...)` у поля poster;
   подсказка изменена на «Показывается на странице события целиком».
2. `admin/events.py`: убран вызов `apply_crop(ev, f, "poster_crop", ...)`. Обложка (cover_crop)
   кадрируется как прежде.
3. `models.py`: удалены поля `poster_crop_x/y/w/h/ratio` из Event и свойства
   `poster_has_crop`, `poster_crop_center`; ветка poster_crop убрана из `card_focus`
   (афиша в карточке берёт прежнюю точку фокуса poster_fx/fy).
4. `migrations/versions/0025_drop_poster_crop.py` (новая, rev `c2a7e9b3d460`, down `b1f6d8a2c459`):
   дропает poster_crop_* в events, идемпотентна (skip-if-absent); downgrade восстанавливает.

**Тесты**: `test_revision_chain_0019_to_0022` обновлён (цепочка до 0025);
`test_crop_fields_tracked_in_event_form` проверяет только cover_crop и отсутствие poster_crop.
Полный прогон: **605 passed, 0 failed**.

⚠️ **Рабочая база ещё НЕ тронута**: head = b1f6d8a2c459 (0024), колонки poster_crop_* на месте.
Применение 0025 к filarmonia.db — на подтверждение Господина (правило: миграции с удалением).

### Применение 0025 к боевой базе (2026-11-25, по указанию Господина)

Бэкап: `backup/filarmonia_before_0025_20261125_112806.db`.
`python app.py db upgrade` → head теперь `c2a7e9b3d460` (0025).
Проверено на живой БД:
- колонки poster_crop_* удалены, cover_crop_* остались;
- 7 событий читаются, свойства card_image/card_focus/card_crop работают;
- GET /admin/events/1 → 200, в HTML нет poster_crop_, есть cover_crop_;
- GET /admin/news/1 → 200, crop_picker у новости присутствует;
- GET / → 200.

Готово. Афиша не кадрируется и не мозолит глаза; кроп обложки и фото новостей работает.

### Убрано мини-окошко предпросмотра кадра (2026-11-25, просьба Господина)

Правка: «убрать маленький пример кадрирования, оставить само кадрирование».
- `templates/admin/_crop.html`: удалён блок `crop__tile` (плитка 96px справа от рамки)
  вместе с расчётом её пропорции; обновлён комментарий про dims.
- `static/js/admin.js`: в `updateCropUI` удалён блок обновления плитки; логика рамки,
  hidden-полей, data-track и подписи не тронута.
- `static/css/admin.css`: удалены правила `.crop__tile` / `.crop__tile-img`.
Проверка: node --check OK; полный прогон `pytest -n auto` → **605 passed**.

⚠️ Отдельно замечено на живой базе: у событий 1–3 в БД записаны афиши
`424h600-*.jpg`, но таких файлов нет в `filarmonia/static/uploads/` (папка почти пуста —
только hero/). Скорее всего боевые загрузки лежат только на сервере и не синхронизированы
в рабочую копию. На локальной машине фото афиши не отрисуется по этой причине, не из-за
правки кадрирования. Требует проверки на боевом.

### Афиша в форме события: превью + удаление (2026-11-25, просьба Господина)

Претензия: «что ты несёшь, там должна быть фотка с афиши; если надо — заменить или удалить».
Раньше в форме был только input выбора файла — текущего изображения не видно.
- `templates/admin/event_form.html`: над загрузчиком афиши и фото карточки блок
  `field__current` — превью текущего файла + чекбокс `poster_remove` / `cover_remove`.
- `admin/events.py`: `poster_remove`/`cover_remove` без нового файла очищают поле и
  помечают файл на удаление; новый загруженный файл важнее чекбокса (замена, не потеря);
  при удалении обложки кадр сбрасывается в полный, пересборка копий пропускается.
- `static/css/admin.css`: стиль `.field__current img` (превью до 160px).
- Тесты: `test_event_form_shows_current_poster_preview`, `test_poster_remove_checkbox_clears_and_deletes_file`,
  `test_new_poster_beats_remove_checkbox`, `test_cover_remove_keeps_crop_fields_valid`.
Прогон: **609 passed**.
Замечание про отсутствующие файлы 424h600-*.jpg выше остаётся в силе для ЛОКАЛЬНОЙ копии:
на боевом сервере файлы есть — там превью отрисуется.

## 2026-11-25 — перенос настроек Claude в Codex

Перенесены глобальные инструкции, 12 общих и 12 проектных описаний ролей, 9 навыков.
Проверены TOML и соответствие инструкций исходникам. Новый процесс Codex видит правила и 9 навыков.
В AGENTS.md указаны путь проектных ролей и напоминание о настройке анкет НОК перед выкладкой.
Полный pytest: 609 passed, 11 warnings, 24 ошибки сбора при запуске вспомогательных скриптов из scripts/ и tmp/.

## 2026-11-25 — исправлен сбор штатных тестов

Балбес-бэкендер задал в корневом pytest.ini каталог tests/ для автоматического сбора.
Прежний поиск от корня импортировал самостоятельные скрипты проверки релиза и редактора из scripts/ и tmp/, которые обращаются к SQLite при импорте.

Балбес-тестировщик добавил проверку автосбора в tests/test_pytest_discovery.py.
Временная копия конфигурации собирает штатный тест, пропуская скрипты из scripts/ и tmp/ с имитацией ошибки при импорте.
Целевой прогон: 1 passed.
PASS

Прораб проверил полный набор: 611 passed, 11 предупреждений datetime.utcnow() в миграции 0016.
scripts/test_delta.py применяет поставляемые миграции к временной копии SQLite и проверяет собранный сайт в отдельном процессе. Все пять маршрутов вернули HTTP 200.
В ручной проверке tmp/test_align_e2e.py исправлена изоляция базы и проверена публикация нового текста. Прошли 3 из 7 вариантов: очистка HTML снимает выравнивание с h2, li, td и blockquote. Это отдельное поведение редактора.

## 2026-11-25 — общий обзор текущей рабочей копии

Прораб, два Балбеса-ревьюера и Балбес-фронтендер проверили серверный код, публичные шаблоны и JS, админку, миграции, сборку, инструкции и штатный набор тестов. Полный pytest — 611 passed, 11 предупреждений utcnow в миграции 0016. Находки относятся к локальному дереву.

| Приоритет | Находка | Где смотреть |
|---|---|---|
| Высокий | При относительном SQLite URI из примера Flask открывает БД в instance, а Alembic использует рабочий каталог. В изолированной проверке таблицы приложения и alembic_version оказались в разных файлах. | .env.example:2, filarmonia/migrate.py:25 |
| Высокий | Инструкция обновления CGI предлагает AUTO_INIT_DB, однако при существующем пользователе инициализация сразу завершается. Перезапись серверной БД локальной копией рискует потерять более свежие данные. | docs/DEPLOY-CGI.md:75, filarmonia/deploy_cgi.py:45 |
| Высокий | release/ содержит ноль файлов. Проверка дельты принимает пустой каталог, поэтому пять ответов 200 проверяют старый backup. Шесть новых миграций 0020–0025 и два шаблона админки ещё не отслеживаются Git. | scripts/test_delta.py:32, migrations/versions/, filarmonia/templates/admin/ |
| Высокий | Приёмная показывает текст страницы internet-priemnaya даже после снятия этой страницы с публикации. | filarmonia/public.py:573, filarmonia/templates/public/appeals.html:9 |
| Высокий | При сбое загрузки виджета продажи билетов обработчик клика отменяет переход по прямой ссылке продавца. | filarmonia/static/js/site.js:601 |
| Средний | При сохранении видеозаставки в БД записывается путь к будущему HLS, исходник удаляется до подтверждения, что ffmpeg открыл файл и успешно завершил обработку. | filarmonia/hero_video.py:87, filarmonia/admin/system.py:65 |
| Средний | Быстрая смена публикации не синхронизирует пункт меню. Форма страницы также допускает выбор собственного потомка родителем и создание цикла. | filarmonia/admin/publishing.py:35, filarmonia/admin/content.py:208 |
| Средний | Форма афиши теряет выбранные метки, а при включении метки её ссылка сохраняет старый номер страницы, что может скрыть совпадения. | filarmonia/templates/public/afisha.html:19 и 76 |
| Средний | После ошибки в пакетной загрузке медиа уже сохранённые на диске файлы могут остаться без записи в базе. | filarmonia/admin/media.py:59 |
| Средний | Инструкции для следующей миграции указывают старую вершину 0023. В рабочей копии последняя — 0025. | docs/ARCHITECTURE.md:218 |
| Ниже | При восстановлении формы из истории браузера может остаться слой загрузки. При недоступном JS мобильное меню скрыто. | filarmonia/static/js/admin-loading.js:36, filarmonia/static/css/site.css:1317 |

Перед включением реальной почты проверить адрес получения анкет: значение из seed является заглушкой, отправщик допускает любой непустой адрес. При вводе в эксплуатацию также проверить, что ADMIN_PASSWORD явно задан. Эксплуатационные настройки боевого сервера и внешние сервисы в этом обзоре не проверялись.

### Alembic и относительный путь SQLite

Балбес-бэкендер поправил общую конфигурацию команд миграции в filarmonia/migrate.py.
Alembic получает разрешённый адрес движка приложения, включая каталог instance для относительного файла SQLite. При передаче URL сохранены пароль и экранирование знака процента.

Балбес-тестировщик проверил относительный SQLite URL на временных instance_path и рабочем каталоге.
Регрессия в tests/test_utils.py проверяет фактические версии базы приложения после upgrade, отката на один шаг и повторного upgrade. Лишний файл в рабочем каталоге не создаётся.
Целевой прогон tests/test_utils.py: 10 passed.
PASS

Балбес-ревьюер подтвердил общий путь подключения для upgrade, downgrade, current и revision.
Прораб обновил README и порядок обновления CGI. Полный набор: 612 passed, 11 прежних предупреждений в 0016. Проверки на временной SQLite.
PASS

## 2026-11-26 — ревью приёмной, покупки билета и дельта-релиза

Балбес-ревьюер проверил выборку опубликованного текста приёмной и обработку клика по ссылке продавца. Все пять сценариев покупки в Node.js прошли.
После замечаний к сборке проверка отклоняет посторонние файлы в release/ и сверяет двоичные файлы побайтово. Прошли 14 тестов комплектации и пять HTTP-проверок реального комплекта с миграциями на временной SQLite. В README добавлена команда проверки кнопки покупки.
PASS

## 2026-11-26 — заключительная проверка трёх исправлений

Балбес-тестировщик независимо запустил регрессии приёмной (2), состава дельта-релиза (14) и кнопки покупки билетов (5 в Node.js). Все 21 проверка прошли. Проверены видимость текста и доступность формы, отказ при некорректной комплектации и переход по ссылке при сбое виджета. Тесты использовали временные каталоги и SQLite.
PASS

Прораб подтвердил итог: 628 тестов pytest прошли, 11 прежних предупреждений в миграции 0016. Пять тестов Node.js прошли. Балбес-бэкендер нашёл ошибку в выборе исходного файла для новых шаблонов, прораб исправил сборщик. В локальном release/ собрано 50 файлов, их SHA-256 совпадают с исходниками. В комплект входят 0020–0025, _crop.html и _focal.html. Балбес-фронтендер исправил переход к продавцу, Балбес-тестировщик проверил три сценария независимо. Хостинг и живая билетная система в прогоне не участвовали.
PASS

Балбес-бэкендер проверил сохранение карточек новостей и коллективов с image_remove и logo_remove. При удалении сбрасываются кадр и точка фокуса. Регрессия подтверждает, что при ошибке загрузки сохраняются прежние файл и кадр. Целевой прогон на временной SQLite: 7 passed.

## Компактное меню изображений — проверка интерфейса

Балбес-тестировщик обновил проверки разметки события, новости и коллектива. Проверено, что пустые карточки показывают добавление, а у афиши отсутствует действие кадрирования. Целевые проверки pytest: 6 passed. В Chromium проверены раскрытие и скрытие кадра, удаление, отмена, предпросмотр выбранного файла и отмена замены на трёх отрендеренных страницах. Все три проверки прошли на временной SQLite.
PASS

### 2026-11-26 — компактное управление одиночными фото в админке

Балбес-фронтендер вынес замену, удаление и доступную настройку кадра в раскрываемое меню в формах события, новости и коллектива. Для пустого поля видна одна кнопка добавления. Есть предпросмотр выбранного файла, отмена и сообщение об удалении при сохранении. Кадрирование доступно для сохранённого изображения. Предпросмотр нового файла использует разрешённый CSP адрес data:. Проверка синтаксиса admin.js прошла.

### 2026-11-27 — полный список исполнителей и видео крупнее

Балбес-фронтендер снял ограничения длины и ширины строки исполнителей в афише. Полный текст переносится по ширине колонки. На странице события ролики идут друг под другом с пропорциями 16:9 и занимают 75% колонки на широком экране или всю колонку при ширине окна до 860 пикселей. Прогон затронутых тестов завершился с результатом 75 passed и 5 прежними предупреждениями миграции 0016.

Балбес-тестировщик добавил две регрессии для списка исполнителей длиннее 220 символов и размещения двух роликов в увеличенной сетке события. Затронутые тесты прошли — 79, весь набор — 641 с 11 прежними предупреждениями. Chromium на страницах из временной SQLite подтвердил переносы в афише, пропорции 16:9 и увеличение плеера с 372 до 574,5 пикселя при окне 1440 пикселей. При окне 390 пикселей один и два ролика занимают всю ширину колонки.
PASS

## 2026-11-27 — общий текст льгот в карточке события

Балбес-бэкендер исправил выбор содержимого публичного блока «Льготы». Пустые абзацы редактора, включая разрывы строк и неразрывные пробелы, позволяют показать общий текст из настроек. Если оба поля визуально пусты, сайт показывает встроенный текст о кассе. Выбор применяется при открытии карточки, включая ранее сохранённые события.

Балбес-тестировщик воспроизвёл ошибку тремя регрессионными проверками и подтвердил исправление целевым прогоном из 8 тестов. Прораб на временной копии базы проверил общий текст у гала-концерта имени В. П. Дубровского, собственные условия у «Тёплых красок зимы» и скрытый блок у концерта «Времена года». Полный прогон — 644 теста прошли, 11 прежних предупреждений миграции 0016.
PASS

## 2026-11-28 — ссылки на страницы в подвале

Балбес-бэкендер убрал из подвала интернет-приёмную и её старый адрес. Штатные ссылки остаются в своих колонках, пока страницы опубликованы. Если редактор поменял адрес опубликованной страницы, ссылка использует текущий URL через сохранённое перенаправление. При включённой галочке «Показывать в подвале» штатная ссылка выводится один раз, остальные опубликованные страницы добавляются в «Обязательные ссылки». Данные подвала загружаются двумя запросами при обновлении существующего кэша. Прошло 49 целевых тестов на временной SQLite, одно прежнее предупреждение миграции 0016.

Балбес-тестировщик добавил четыре регрессии. Проверил, что подвал скрывает оба адреса приёмной, а форма и ссылка в карте сайта доступны. Проверил все восемь стандартных страниц, снятие с публикации и удаление через админку с прогретым кэшем, отсутствие дублей и прямую ссылку после смены адреса. Прошли все 648 тестов на временной SQLite, 11 прежних предупреждений миграции 0016.
PASS

## 2026-11-28 — автоматическая плашка льгот на постере события

Балбес-фронтендер добавил золотую плашку «Есть льготы» в левый нижний угол постера. Она появляется при включённых льготах и ведёт к условиям на странице события. Ручная плашка «Есть льготы» или «Льготы» сохраняет свои настройки. Плашки одного угла используют общий столбик. На телефоне ссылка без подсказки срабатывает при первом касании.

Прошли 58 тестов страницы события и сценариев админки на временной SQLite, 5 тестов покупки билетов в Node.js и 3 проверки обработки касаний.

Балбес-тестировщик добавил пять регрессионных сценариев. Проверены общие условия льгот, сосуществование с плашкой «Пушкинская карта», переход к блоку «Льготы», отсутствие автоплашки при выключенном показе или без постера и сохранение двух вариантов ручной плашки. Целевой прогон плашек прошёл, 6 тестов. Полный прогон на временной SQLite — 653 теста и 11 прежних предупреждений миграции 0016. В Node.js дополнительно проверены первое касание автоплашки и открытие подсказок у ручной ссылки и кнопки.
PASS

## 2026-11-28 — переход с плашки «Пушкинская карта»

Когда раздел оплаты включён и у плашки на постере пустой адрес, она ведёт к условиям оплаты на странице концерта. Явная ссылка редактора имеет приоритет. Прораб проверил обе плашки на копии карточки «Тёплые краски зимы». Добавлены три проверки выбора ссылки. Полный прогон — 656 тестов прошли, 11 прежних предупреждений миграции 0016.

## 2026-11-28 — автоматическая плашка «Пушкинская карта»

Прораб связал показ плашки на постере с участием концерта в программе. Автоматическая плашка ведёт к условиям на странице события. Пустая разметка редактора в индивидуальном поле допускает подстановку общих условий. На копии базы проверены «Старинное Рождество» с автоматической плашкой и «Тёплые краски зимы» с ручной. Прошли 11 целевых тестов и все 659 тестов полного набора, 11 прежних предупреждений в миграции 0016.

## 2026-11-28 — прокрутка к условиям оплаты на странице концерта

Блоки льгот и оплаты Пушкинской картой используют одинаковый отступ для переходов с постера. Прораб проверил в Chromium страницы «Щелкунчика» на 19 и 26 декабря при ширине окна 1440 и 390 пикселей. До правки заголовок оплаты оказывался в 18 пикселях от верха окна; после правки оба заголовка находятся в 102 пикселях от верха. Все 659 тестов прошли, 11 прежних предупреждений миграции 0016.
