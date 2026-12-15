# Аудит зависимостей Автосервиса

Проверено 14 декабря 2026 г. по открытому каталогу Snyk для указанных версий и открытым карточкам Safety для трёх пакетов. Инвентарь включает 17 прямых и транзитивных зависимостей базового приложения и драйвер тестового PostgreSQL. Отсутствие записи означает только результат поиска в указанном источнике. Данные не определяют достижимость ошибки в приложении. Нативные библиотеки PostgreSQL и компоненты операционной системы за пределами обзора.

| Пакет | Проверенная версия | Результат | Источник |
|---|---|---|---|
| annotated-doc | 0.0.5 | В открытой карточке пакета записей не показано | [Safety](https://getsafety.com/packages/pypi/annotated-doc) |
| annotated-types | 0.8.0 | В открытой карточке пакета записей не показано | [Safety](https://getsafety.com/packages/pypi/annotated-types) |
| anyio | 4.14.2 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/anyio/4.14.2) |
| asgiref | 3.12.1 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/asgiref/3.12.1) |
| click | 8.5.0 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/click/8.5.0) |
| django | 6.1.1 | Найдены записи, в требованиях закреплена версия 6.1.4 | [Snyk](https://security.snyk.io/package/pip/django/6.1.1) |
| fastapi | 0.141.1 | Найдены записи, в требованиях закреплена версия 0.163.2 | [Snyk](https://security.snyk.io/package/pip/fastapi/0.141.1) |
| h11 | 0.16.0 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/h11/0.16.0) |
| idna | 3.19 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/idna/3.19) |
| pydantic | 2.13.5 | Найдены записи, в требованиях закреплена версия 2.14.4 | [Snyk](https://security.snyk.io/package/pip/pydantic/2.13.5) |
| pydantic-core | 2.46.5 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/pydantic-core/2.46.5) |
| sqlparse | 0.6.0 | Найдены записи, в требованиях закреплена версия 0.6.1 | [Snyk](https://security.snyk.io/package/pip/sqlparse/0.6.0) |
| starlette | 1.6.0 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/starlette/1.6.0) |
| typing-extensions | 4.16.0 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/typing-extensions/4.16.0) |
| typing-inspection | 0.4.4 | В открытой карточке пакета записей не показано | [Safety](https://getsafety.com/packages/pypi/typing-inspection) |
| tzdata | 2026.4 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/tzdata/2026.4) |
| uvicorn | 0.52.4 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/uvicorn/0.52.4) |
| psycopg | 3.2.9 | Для версии прямые уязвимости в карточке не указаны | [Snyk](https://security.snyk.io/package/pip/psycopg/3.2.9) |

Версии для установки изменены в requirements.txt. Пакеты с исправлениями не были доступны установщику в проверенном окружении. Журналы тестов указывают версии фактического запуска в environment-sqlite.json и environment-postgres.json. Полный контроль новой установки требует сборки окружения из обновлённого файла, повторной инвентаризации и прогона тестов.
