# Передача verification участнику 3

Это актуальная собранная версия участника 2. Предыдущие ZIP-обновления устанавливать поверх неё не нужно. Сырые ответы и выполненная разметка лежат отдельно от кода запуска; при интеграции не передавайте их модели.

## 1. Что передано

| Путь от корня комплекта | Назначение |
|---|---|
| code/src/verification.py | Предварительная научная проверка claim по кандидатам retrieval |
| code/src/llm_client.py | Локальный или иной совместимый API, JSON Schema, параметры модели |
| code/src/validation.py | Проверка шести полей и существования/допустимости bid |
| code/prompts/verification.txt | Системный промпт verification |
| code/schemas/prediction.schema.json | Схема ответа; локальные issue_tags |
| code/src/baseline.py, context.py | Зафиксированный однопроходный baseline |
| code/run.py | Режимы baseline и verification; полного agent пока нет |
| code/scripts/score.py | Метрики после появления final_annotations |
| code/data/ | Исходные inputs, метаданные и полные JSON статей; подготовлены участником 1 |
| data/submission/ | 12 manual, 12 llm_raw, 12 llm_corrected участника 2 для объединения с командными файлами |
| logs/baseline_p2_qwen_bm25_v1/ | 12 исходных журналов фактического baseline |
| reports/ | Текст для общего отчёта, статистика, вклад и тесты |

Не заменяйте чужой существующий src целиком. Сначала сравните одноимённые файлы. Если общего кода ещё нет, папку code можно использовать как стартовую рабочую папку; добавить retrieval и self-check и объединить run.py. В комплекте сохраняется прежний импорт src.*.

## 2. Контракт retrieval → verification

Retrieval получает исходный claim и полный paper JSON, ищет по всем блокам и возвращает список уникальных существующих ID из этой статьи. В JSONL для отдельного запуска ожидается ровно такой формат:

```json
{"instance_id":"synthetic_1","candidate_bids":["b001","b002"]}
```

Это синтетический пример формата, не готовые evidence для реального claim. Для каждого выбранного instance_id нужен свой объект. Если retrieval возвращает объекты со score, извлеките bid в список, а подробное ранжирование сохраните в его собственных логах.

Нельзя подставлять в candidate_bids ID из manual, llm_corrected или final. Нельзя переписывать исходный текст evidence: verify_claim сама извлечёт его из полного paper по ID. У каждого кандидата адрес определяется парой paper_id + bid.

Для сопоставимости с baseline зафиксируйте ту же Qwen3 4B, temperature=0, reasoning_effort=none и явный бюджет evidence. У baseline использованы 8 блоков и до 12 000 символов. Агент может использовать другую обоснованную стратегию поиска, но различия бюджета нужно описать. JSON Schema и набор issue_tags должны оставаться согласованными.

## 3. Вызов внутри агента

После настройки client и получения кандидатов:

```python
from src.verification import verify_claim
from src.context import serialize

by_id = {b['bid']: b for b in paper['blocks']}
# ranked_bids сформирован общим retrieval, не ручной разметкой.
if len(serialize([by_id[eid] for eid in ranked_bids])) > 12000:
    raise ValueError('Evidence exceeds the frozen context budget')

preliminary = verify_claim(
    instance=instance,
    paper=paper,
    candidate_bids=ranked_bids,
    client=client,
    log_dir='logs/agent_verification',
    context_info={
        'strategy': 'team_retrieval',
        'selected_bids': ranked_bids,
    },
    stage='verification',
)
```

Словари instance и paper должны соответствовать статье текущего claim. Путь prompts и schema разрешается относительно файлов реализации. Поэтому переносите verification вместе с prompts и schemas, сохраняя структуру code/src, code/prompts, code/schemas.

Функция возвращает ровно:

```json
{
  "instance_id":"synthetic_1",
  "verdict":"warranted",
  "confidence":0.8,
  "predicted_eids":["b002"],
  "issue_tags":[],
  "rationale_short":"Explanation based on the source."
}
```

Это пример структуры, а не результат нашего эксперимента. Для достаточного доказательства выбираются только реально подтверждающие блоки. Пустой список кандидатов разрешён; он не должен заставлять систему придумывать evidence.

## 4. Что должен сделать self-check

Предварительный ответ нельзя сразу назвать agent_raw. После него нужен отдельный исполняемый шаг:

- Проверить, что evidence действительно относится к claim, а не только содержит похожие слова.
- Сверить число, модель, датасет, метрику, строку и столбец таблицы, условия и направление сравнения.
- Проверить согласованность verdict и rationale: warranted не должен сопровождаться объяснением «не подтверждается».
- При необходимости запросить новый поиск по всей статье, зафиксировав причину и ограничения цикла.
- Сохранить исходное предварительное решение, отдельный ответ self-check и причины изменений.

Техническая validate_prediction проверяет адреса и JSON, но не делает перечисленную научную перепроверку. Нельзя выдать её за отдельный self-check. Нельзя передавать этому шагу manual/final как подсказку. Согласуйте конечный лимит шагов, чтобы агент не выполнял бесконечный поиск.

После self-check ещё раз проверьте финальный JSON по исходной статье. Если второй шаг использовал другой контекст, predicted_eids должны относиться к тем блокам, которые он действительно получил. Только затем записывайте agent_raw.jsonl. Исправления человеком — в отдельный agent_corrected.jsonl.

## 5. Отдельная проверка integration без self-check

Из папки code, с готовыми кандидатами retrieval:

```powershell
$env:NO_PROXY="localhost,127.0.0.1,::1"
$env:LLM_BASE_URL="http://127.0.0.1:11434/v1"
$env:LLM_MODEL="qwen3-claims"
$env:LLM_API_KEY="ollama"
python run.py --method verification --input data/submission/inputs.jsonl --candidates outputs/retrieval_candidates.jsonl --output outputs/verification_preliminary.jsonl --paper P02 P03 --structured-output --reasoning-effort none --temperature 0 --max-context-chars 12000 --max-output-tokens 1500 --timeout-seconds 1800 --logs-dir logs/verification_integration
```

Предварительно можно добавить --dry-run. Имена outputs должны быть новыми: программа не перезаписывает существующие raw. Это запуск только verification, не полный агент и не новая версия baseline.

Вызов полного агента по заданию должен реализовать общий run.py --method agent. Сейчас этот режим в переданном CLI отсутствует; его собирает участник 3 после подключения всех этапов.

## 6. Окружение и проверки

Python 3.10+; core transport, baseline и verification используют стандартную библиотеку. jsonschema из requirements нужен скрипту общей схемной валидации. Модель должна быть установлена локально:

```powershell
ollama pull qwen3:4b
ollama create qwen3-claims -f configs/Modelfile.qwen3
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

В актуальной сборке прошли 15 синтетических тестов. Реальный baseline подтверждён 12 пользовательскими логами. Общий агент пока не тестировался, и оценок его качества нет.

Температура 0 не является обещанием абсолютной воспроизводимости между разными версиями сервера или моделями. Перед общим экспериментом сохраните ollama --version, ollama list, параметры модели и commit кода. Системный промпт и сообщения уже фиксируются в trace. Конфигурация num_ctx=32768 относится к стороне Ollama, а не к символьному бюджету контекста Python-кода.

## 7. Объединение разметки

Записи участника 2 объединяются по instance_id с записями других участников:

- manual_p2.jsonl → общий manual.jsonl;
- llm_raw_p2_qwen_bm25_v1.jsonl → общий llm_raw.jsonl;
- llm_corrected_p2.jsonl → общий llm_corrected.jsonl.

У каждого instance_id должна быть одна запись в соответствующем файле. ID участника 2 — participant_02. reviewer_id=participant_02 в manual/llm_corrected означает личную проверку; это не запись независимого рецензирования. Для final нужен другой reviewer_id и реальное согласование. Не менять instance_id, paper_id, тексты статей или bid после начала разметки.

P05 оставлена для контрольной оценки и не использовалась для текущей настройки baseline. Не настраивайте на ней промпты, retrieval или self-check; сначала зафиксируйте алгоритм и параметры, потом выполните контрольный запуск.

## 8. Что вернуть участнику 2

Работающий общий код/commit, команду запуска и фактические настройки; agent_raw и промежуточные логи для его 12 claims. После этого участник 2 проверит ответы, запишет изменения и реальное время, подготовит agent_corrected и сравнение с baseline. Предварительные выходы verification не заменяют эти материалы.
