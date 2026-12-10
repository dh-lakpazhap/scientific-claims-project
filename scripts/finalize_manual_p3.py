import json
from pathlib import Path

folder = Path("data/partial/participant_03")
source = folder / "manual_draft.jsonl"
target = folder / "manual.jsonl"

rows = [
    json.loads(line)
    for line in source.read_text(
        encoding="utf-8"
    ).splitlines()
]

updates = {
    "claim_015": "Расчет по Table S3 подтверждает значения: 1,53 для SSME и 3,44 для BC.",
    "claim_016": "Блоки b125 и b128 подтверждают общее ухудшение качества SSME-M. Таблицы содержат отдельные исключения на SARS-CoV Inhibition. Утверждение не требует превосходства во всех экспериментах.",
    "claim_017": "Блок b086 подтверждает сопоставимое вознаграждение и расход VRAM 81,3 против 44,4 ГБ. Увеличение составляет 83,1%.",
    "claim_026": "Результаты относятся к critical outcome prediction на MIMIC-IV. Обратные значения RMAE 0,19, 0,39 и 0,42 подтверждают снижение ошибки в 5,3, 2,6 и 2,4 раза.",
    "claim_028": "В b078 определена задача pick-and-place, а в b079 подтверждено превосходство PPO над GRPO и DPO."
}

for row in rows:
    sid = row["instance_id"]

    if sid in updates:
        row["rationale"] = updates[sid]

    if sid == "claim_026":
        row["supporting_eids"] = [
            "b133", "b135", "b137", "b138"
        ]

    while True:
        try:
            minutes = float(
                input(f"{sid}: minutes = ").replace(",", ".")
            )
            if minutes <= 0:
                raise ValueError()
            break
        except ValueError:
            print("Enter positive measured time.")

    row["human_minutes"] = minutes

with target.open("w", encoding="utf-8") as f:
    for row in rows:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

print("Saved:", target)
print("Records:", len(rows))
print("Total minutes:", sum(r["human_minutes"] for r in rows))
