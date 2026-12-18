# Посылка · Справочная магазина

[Задать вопрос](https://darksoft010210.github.io/ai-rag-telegram-assistant/) · [Open the English demo](https://darksoft010210.github.io/ai-rag-telegram-assistant/?lang=en&topic=cost) · [Справочник](docs/handbook.json) · [Контрольные вопросы](tests/acceptance.json)

Покупатель спрашивает, сколько хранится заказ. Справочная показывает выдержку из правил магазина. По ссылке под ответом можно проверить полный текст раздела. Если покупка повреждена или в справке нет ответа, появляется черновик для оператора.

[![Чат с ответом о сроке хранения и ссылкой на раздел 02.1](docs/parcel.png)](https://darksoft010210.github.io/ai-rag-telegram-assistant/)

## Что попробовать

- Откройте [условия доставки](https://darksoft010210.github.io/ai-rag-telegram-assistant/?topic=cost) и нажмите на номер раздела. Сверьте порог бесплатной доставки со справочником.
- Напишите «Как получить копию чека?» и переключите язык на EN. Формулировка вопроса сохранится, ответ откроется на английском.
- Выберите [«Проблема с заказом»](https://darksoft010210.github.io/ai-rag-telegram-assistant/?topic=problem) или спросите о гарантии. Сравните черновик TXT и карточку JSON для очереди. Ничего не отправляется.

Магазин и правила вымышлены. Публичная страница ищет ответ в браузере. История ограничена последними 20 вопросами в памяти вкладки. Не вводите личные данные. В текстовом черновике индивидуальные обращения скрываются по простым правилам. Фильтр может пропустить чувствительные сведения.

## Когда нужен оператор

Откройте [пример с повреждённой посылкой](https://darksoft010210.github.io/ai-rag-telegram-assistant/?topic=problem) и нажмите «Для очереди · JSON». Проверьте описание, скачайте файл дважды и сравните номера. Оба файла описывают одно обращение.

В [карточке](examples/parcel-ticket.json) есть версия формата, случайный идентификатор, язык, причина, редакция справочника и короткое описание. Текст из чата не копируется в JSON. В готовом примере подставлено вымышленное описание. Для своего вопроса напишите его отдельно. Используйте только учебные данные. [Проверка полей](docs/ticket.mjs) отсекает некоторые ссылки и контакты, но не гарантирует обезличивания.

Номер и содержимое фиксируются при первом скачивании. Повторный экспорт того же сообщения сохраняет их даже при смене языка. Для нового обращения задайте новый вопрос. Загрузка файла в рабочую CRM и отправка оператору не выполняются.

## Как устроен поиск

В [справочнике](docs/handbook.json) восемь тем и 107 формулировок на двух языках. [Скрипт индексации](scripts/index_handbook.py) рассчитывает веса символьных триграмм методом TF-IDF в scikit-learn. На запросе [Python](src/support.py) и [JavaScript](docs/desk.mjs) отбирают темы по словарю и сравнивают нормированные векторы. При слабом совпадении, спорном выборе или вопросе по конкретной покупке нужен оператор. Значение `similarity` описывает близость строк. Оно не оценивает вероятность правильного ответа.

Текст ответа берётся дословно из выбранной статьи. Платная модель не нужна. Вопрос о сроке хранения заказа получит ссылку на правила. Если покупатель ищет адрес конкретного пункта выдачи или спрашивает о возврате денег по своему заказу, помощник предложит обратиться к оператору.

[Набор проверок](tests/acceptance.json) составлен вручную и использовался при настройке. В нём 56 запросов на конкретную статью и 40 обращений для оператора. Набор помогает заметить ошибки при изменении правил. Точность на реальных обращениях не измерялась. Возможны пропуски и неверный выбор темы.

## Запуск

В чистой виртуальной среде Python 3.12+ из корня репозитория выполните

```bash
python -m pip install -r requirements.txt
python -m uvicorn src.app:app --host 127.0.0.1 --port 8000
```

[Справочная](http://127.0.0.1:8000/) загружается со статическими данными. Для серверных интеграций есть отдельный [FastAPI](http://127.0.0.1:8000/docs) с тем же справочником. Также доступен `docker compose up --build`. Порт в Compose привязан к локальному компьютеру.

```http
POST /api/support HTTP/1.1
Content-Type: application/json

{"question":"How do I return a product?", "lang":"en"}
```

У ответа с `route=answer` есть `answer`, `source`, `revision` и `similarity`. Для `route=operator` возвращается причина без выдуманного текста и без исходного вопроса. CRM или очередь операторов в демо не подключены.

Для собственного тестового бота задайте переменную окружения `TELEGRAM_BOT_TOKEN` и запустите `python -m src.bot`. Только эта команда включает опрос Telegram. Бот отвечает в личных чатах, показывает номер раздела, не пересылает сообщения. Для проверки без Telegram служат тесты с имитацией транспорта.

## Только API справочной

Чтобы проверить интеграцию без Telegram, каталога, заказов и платежей, после установки зависимостей запустите отдельное приложение. Для примеров используйте вымышленные вопросы.

```bash
python -m uvicorn src.support_api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

В другом окне PowerShell выполните

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/support -Method Post -ContentType 'application/json' -Body '{"question":"How do I return a product?","lang":"en"}'
```

В ответе на этот запрос будут `route=answer` и `source.section=03.1`. Для вопроса о повреждённой посылке вернутся `route=operator` и причина. Сообщение не отправляется. [Схема OpenAPI 3.1](examples/support.openapi.json) содержит пять пар запросов и ответов. У запущенного приложения она доступна по адресу [GET /openapi.json](http://127.0.0.1:8000/openapi.json).

В этом режиме доступен один прикладной метод `POST /api/support`. Размер тела ограничен 8 192 байтами. Длина вопроса после удаления пробелов по краям — от 2 до 500 символов. При ошибке проверки API возвращает краткое описание без содержимого запроса. Для размещения в интернете отдельно настройте HTTPS, ограничение частоты запросов и правила хранения журналов. GitHub Pages обслуживает только браузерное демо.

## Проверки и пересборка

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.evaluate
python -m scripts.export_support_api --check
node --test tests/desk.test.mjs tests/ticket.test.mjs
```

Для изменения базы отредактируйте обе версии статей, примеры, правила выбора темы и номер редакции в `docs/handbook.json`. Обновите ожидаемые результаты в тестах для новых сценариев. Затем пересоберите веса и перезапустите сервер.

```bash
python -m pip install -r requirements-index.txt
python -m scripts.index_handbook
python -m scripts.index_handbook --check
python -m scripts.export_support_api
```

## Отдельные учебные примеры

`POST /api/ask` показывает этап подготовки контекста для RAG на двух англоязычных документах. Он возвращает выдержки и заготовку запроса к модели. Внешний LLM не вызывается.

`/tma` и `/api/orders` показывают создание тестового заказа в памяти процесса. Суммы и сроки в этом наборе — тестовые значения. Если серверу задан `TELEGRAM_BOT_TOKEN`, для заказа нужны подписанные данные Telegram. Обработчик `/webhooks/payment` отключён до задания `PAYMENT_WEBHOOK_SECRET` и принимает только демонстрационный формат HMAC. Для реальных платежей нужны реализация конкретного провайдера и постоянное хранилище. Эти примеры предназначены для локальной проверки.

## English

To test a server integration, install `requirements.txt` and run `python -m uvicorn src.support_api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log`. This app exposes only `POST /api/support` and `GET /openapi.json`. [The OpenAPI 3.1 file](examples/support.openapi.json) includes five example exchanges. Send synthetic text only. A review response does not deliver a ticket. The public browser demo needs no API server.

[Try the English support desk](https://darksoft010210.github.io/ai-rag-telegram-assistant/?lang=en&topic=cost) or [view a screenshot](docs/support-en.png). Ask about a return, read the cited policy, then try a damaged parcel. The browser creates an unsent draft when a person should review the question. The sample shop is fictional. The browser, FastAPI endpoint and optional aiogram bot use the same bilingual handbook. Retrieval is local and extractive. No LLM, payment service or CRM is connected.

The [damaged parcel example](https://darksoft010210.github.io/ai-rag-telegram-assistant/?lang=en&topic=problem) offers a separate JSON ticket. Preview the short fictional note before downloading. Repeated downloads retain the original ticket ID and content. The JSON file omits the original chat message. Use sample data only.

Golos Text is bundled under the [SIL Open Font License](docs/fonts/OFL.txt).
