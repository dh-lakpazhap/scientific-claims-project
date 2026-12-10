# Актуальный код участника 2

Baseline и verification готовы. Сохранённый baseline на 12 claims находится на уровень выше, в data/submission и logs. Повторять его для получения этих результатов не требуется. Общий агент пока не реализован: --method agent отсутствует.

Python 3.10+. Открой терминал в этой папке:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/validate.py --kind input --path data/submission/inputs.jsonl
python run.py --method baseline --input data/submission/inputs.jsonl --output outputs/unused_preflight.jsonl --paper P02 P03 --context-strategy bm25 --top-k 8 --max-context-chars 12000 --dry-run
```

Тесты и dry-run не используют реальную модель. Синтетические ответы тестов не являются экспериментальными predictions. Нужные настройки реального запуска и контракт интеграции описаны в ../docs/integration_participant3.md. Модель конфигурируется файлом configs/Modelfile.qwen3 и окружением:

```powershell
$env:NO_PROXY="localhost,127.0.0.1,::1"
$env:LLM_BASE_URL="http://127.0.0.1:11434/v1"
$env:LLM_MODEL="qwen3-claims"
$env:LLM_API_KEY="ollama"
```

LLM_API_KEY=ollama — формальная строка для локального сервера, не облачный секрет. .env.example не загружается автоматически. Для реального запроса нужны запущенная Ollama и установленная модель.

Короткая отдельная демонстрация, если она нужна на защите:

```powershell
python run.py --method baseline --input data/submission/inputs.jsonl --output outputs/demo_003.jsonl --instance-id claim_003 --context-strategy bm25 --top-k 8 --max-context-chars 12000 --structured-output --reasoning-effort none --temperature 0 --max-output-tokens 1500 --timeout-seconds 1800 --logs-dir logs/demo_003
```

Файл demo_003.jsonl должен быть новым. При повторении выбирайте другое имя: raw-выходы не перезаписываются. API-ошибка или неверный JSON не подменяются insufficient; trace сохраняется. Модель отвечает один раз.

Блоки данных подготовлены участником 1 и не относятся к новому авторству участника 2. Код и оформление созданы с помощью ИИ; фактические личные действия описаны в ../reports/contributions_participant2.md. Контрольная P05 включена в корпус, но не должна использоваться для подбора настроек.
