# PR: Защита от ответа «Понял задачу. Жду входные данные» в AI-нормализаторе продуктов

## Проблема

В логах появилось:

```text
2026-12-01 17:39:54,532 - app.core.ai_engine - WARNING - Понял задачу. Жду входные данные.
```

Причины:
1. Input не обёрнут в явный контракт — модель не отличает данные от инструкции.
2. Промпт не запрещал служебные ответы и «ожидание данных».
3. Код вызывал модель даже при пустом/отсутствующем input.
4. Ответ модели не валидировался по формату — «Понял задачу…» уходил дальше по пайплайну.

## Решение

1. Промпт `v10`: добавлен жёсткий контракт `<INPUT>...</INPUT>`, запрет на служебные фразы, отказ при отсутствии/пустоте блока.
2. User-сообщение всегда формируется как `<INPUT>\n{raw}\n</INPUT>`.
3. Код-гард: не вызываем модель при пустом input, валидируем ответ по формату.
4. Тесты на сценарии: пустой input, отсутствующий input, валидный JSON, «ожидание данных» от модели.

## Изменённые файлы

| Файл | Что меняется |
|---|---|
| `app/prompts/product_normalizer_v10.md` (или `.py` с константой) | новый текст промпта v10 |
| `app/core/ai_engine.py` | сборка сообщений, пре-чек пустого input, валидация ответа |
| `app/services/product_normalizer.py` | вызывает `ai_engine` с новым контрактом |
| `tests/test_ai_engine.py` | тесты на отказы и формат |
| `tests/test_product_normalizer.py` | интеграционный тест полного цикла |

---

## 1. Промпт

Файл: `app/prompts/product_normalizer_v10.md` — полностью текст из предыдущего сообщения (версия 10). Ключевые добавления:

- раздел `# ЖЁСТКИЙ КОНТРАКТ ВХОДА`
- уточнён п. 7 в `# КРИТЕРИИ ОТКАЗА`
- усилен `# ФОРМАТ ОТВЕТА`
- в `# АЛГОРИТМ` добавлены шаги 1–2 (проверка `<INPUT>`)
- в `# САМОПРОВЕРКА` добавлены п. 1 и п. 10

---

## 2. `app/core/ai_engine.py`

### Было

```python
async def normalize_products(raw_input: str | None) -> str:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": raw_input or ""},
    ]
    response = await call_model(messages)
    logger.warning(response) if "Понял" in response else logger.info("ok")
    return response
```

### Стало

```python
REFUSAL = "Ошибка: Входные данные не являются списком продуктов. Повторите запрос."


def build_messages(system_prompt: str, raw_input: str | None) -> list[dict]:
    text = (raw_input or "").strip()
    user_content = f"<INPUT>\n{text}\n</INPUT>"
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]


def is_valid_response(response: str) -> bool:
    r = (response or "").strip()
    if r == REFUSAL:
        return True
    if not r.startswith("{"):
        return False
    try:
        payload = json.loads(r)
    except json.JSONDecodeError:
        return False
    if "products" not in payload or "confidence" not in payload:
        return False
    return isinstance(payload["products"], list)


async def normalize_products(raw_input: str | None) -> str:
    text = (raw_input or "").strip()
    if not text:
        logger.info("empty input, refusing without calling model")
        return REFUSAL

    messages = build_messages(SYSTEM_PROMPT, text)
    logger.debug("ai request payload: %s", messages)

    response = await call_model(messages)
    response = (response or "").strip()

    if not is_valid_response(response):
        logger.warning(
            "invalid model response, first 200 chars: %r",
            response[:200],
        )
        retry = await call_model(messages)
        retry = (retry or "").strip()
        if not is_valid_response(retry):
            logger.error("retry failed, returning refusal")
            return REFUSAL
        return retry

    return response
```

Ключевые изменения:

- **пред-чек пустого input** — модель вообще не вызывается, шума в логах нет;
- **`build_messages`** — единственная точка формирования user-сообщения с `<INPUT>`;
- **`is_valid_response`** — JSON-схема проверяется, «Понял задачу…» отсекается;
- **один ретрай** на невалидный ответ, затем гарантированный отказ;
- лог `WARNING` теперь содержит не сам ответ, а его первые 200 символов — чтобы видеть, что пришло.

---

## 3. `app/services/product_normalizer.py`

Без изменения логики, но явно передаём `raw_input` в `ai_engine` и больше не подставляем промпт в user-строку:

```python
async def run(raw_input: str | None) -> str:
    return await ai_engine.normalize_products(raw_input)
```

Удалить любые места, где `SYSTEM_PROMPT + raw_input` склеивались в одну строку.

---

## 4. Тесты

### `tests/test_ai_engine.py`

```python
@pytest.mark.parametrize("raw", [None, "", "   ", "\n\t"])
async def test_empty_input_does_not_call_model(raw, monkeypatch):
    called = False
    async def fake_call(*a, **k):
        nonlocal called
        called = True
        return "Понял задачу. Жду входные данные."
    monkeypatch.setattr(ai_engine, "call_model", fake_call)

    result = await ai_engine.normalize_products(raw)
    assert result == ai_engine.REFUSAL
    assert called is False


async def test_user_message_wraps_input(monkeypatch):
    captured = {}
    async def fake_call(messages, **k):
        captured["messages"] = messages
        return '{"products": [], "confidence": 0.0}'
    monkeypatch.setattr(ai_engine, "call_model", fake_call)

    await ai_engine.normalize_products("молоко 1 л")
    user = captured["messages"][1]
    assert user["role"] == "user"
    assert user["content"] == "<INPUT>\nмолоко 1 л\n</INPUT>"


async def test_service_phrase_rejected_and_retried(monkeypatch):
    responses = iter([
        "Понял задачу. Жду входные данные.",
        '{"products": [{"name": "молоко", "quantity": 1, "unit": "л"}], "confidence": 0.9}',
    ])
    async def fake_call(*a, **k):
        return next(responses)
    monkeypatch.setattr(ai_engine, "call_model", fake_call)

    result = await ai_engine.normalize_products("молоко 1 л")
    assert result.startswith("{")


async def test_double_service_phrase_returns_refusal(monkeypatch):
    async def fake_call(*a, **k):
        return "Понял задачу. Жду входные данные."
    monkeypatch.setattr(ai_engine, "call_model", fake_call)

    result = await ai_engine.normalize_products("молоко 1 л")
    assert result == ai_engine.REFUSAL
```

### `tests/test_product_normalizer.py` (интеграция)

```python
async def test_normalizer_end_to_end(monkeypatch):
    async def fake_call(messages, **k):
        # валидный ответ модели
        return '{"products": [{"name": "сыр", "quantity": null, "unit": null}], "confidence": 0.8}'
    monkeypatch.setattr(ai_engine, "call_model", fake_call)

    out = await product_normalizer.run("сыр Hochland")
    assert out.startswith("{")
    assert "сыр" in out
```

---

## 5. Checklist для ревью

- [ ] Промпт `v10` задеплоен и используется по умолчанию.
- [ ] Все вызовы модели идут через `ai_engine.normalize_products`, склейки `SYSTEM_PROMPT + raw` нигде не осталось.
- [ ] Пустой input → `REFUSAL` без вызова модели (проверено логом).
- [ ] Невалидный ответ (не `{` и не `REFUSAL`) → один ретрай → `REFUSAL`.
- [ ] В логах WARNING содержит только первые 200 символов ответа, а не полный текст.
- [ ] Покрыто тестами: пустой input, `None`, пробелы, валидный JSON, служебная фраза.
- [ ] Ручной прогон: подать реальный список из продакшн-примера и убедиться, что ответ начинается с `{`.

## 6. Риски и откат

- **Риск:** ретрай увеличивает стоимость вызова при частых невалидных ответах. Митигировано пред-чеком пустого input (основной источник сбоев) и единичным ретраем.
- **Риск:** часть клиентов шлёт input без тегов в user-сообщении и полагается на склейку в коде. Все такие места нужно перевести на `build_messages` — это часть PR.
- **Откат:** вернуть промпт `v9` и предыдущую версию `normalize_products`. Код-гард `is_valid_response` можно оставить — он не ломает валидные ответы.

