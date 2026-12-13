## Итог: правильный user-файл

```text
<INPUT>
{
  "products": [
    {"name":"яйца","quantity":10,"unit":"шт"},
    {"name":"молоко","quantity":1.5,"unit":"л"},
    {"name":"сыр","quantity":null,"unit":null}
  ],
  "persons": 2,
  "persons_assumed": false,
  "confidence": 0.9
}
</INPUT>
```

Больше ничего в user не нужно: схема, язык, JSON-only, требования к шагам и термообработке уже заданы в system-промпте. Если по продуктовым данным не хватает — вернётся пустой `recipes` с `warning`, как заложено в system.

## Если вам нужен именно отдельный «example-файл»

Тогда его содержимое должно быть **точно** тем JSON, который вы ждёте от модели:

```json
{
  "persons": 2,
  "persons_assumed": false,
  "recipes": [
    {
      "title": "Омлет с сыром",
      "servings": 2,
      "difficulty": "легко",
      "cooking_method": "жарка",
      "oven_temp_c": null,
      "doneness": "золотистая корочка снизу, верх схватился, яйца не жидкие",
      "cooling": null,
      "time_total_min": 15,
      "time_active_min": 8,
      "ingredients": [
        {"name":"яйца","quantity":4,"unit":"шт","quantity_estimated":false,"added_base":false,"substitute":null},
        {"name":"молоко","quantity":100,"unit":"мл","quantity_estimated":false,"added_base":false,"substitute":null},
        {"name":"сыр","quantity":50,"unit":"г","quantity_estimated":true,"added_base":false,"substitute":null},
        {"name":"масло","quantity":10,"unit":"г","quantity_estimated":false,"added_base":true,"substitute":null}
      ],
      "steps": [
        {"order":1,"text":"Взбейте 4 яйца с 100 мл молока до однородности, около 2 минут — на поверхности появятся мелкие пузырьки.","duration_min":2},
        {"order":2,"text":"Разогрейте сковороду с 10 г масла на среднем огне 1–2 минуты — масло блестит, но не дымится.","duration_min":2},
        {"order":3,"text":"Вылейте смесь, готовьте под крышкой 5–7 минут на среднем огне — края схватятся, центр станет почти плотным.","duration_min":6}
      ],
      "warning": null
    }
  ],
  "warning": null
}


