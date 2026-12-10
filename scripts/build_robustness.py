import json
import copy
import re
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/robustness"
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "articles").mkdir(exist_ok=True)

PARAPHRASES = {
    "claim_007": (
        "При оценке пяти задач бинарной классификации "
        "с 20 размеченными и 1000 неразмеченными объектами "
        "ошибка оценки метрик у SSME в среднем по задачам "
        "и метрикам в 5,1 раза меньше, чем при использовании "
        "исключительно размеченных данных."
    ),
    "claim_008": (
        "Эксперименты авторов показывают, что по сравнению "
        "с SFT обучение VLA с подкреплением, особенно PPO, "
        "обеспечивает лучшее обобщение при понимании инструкций "
        "и более устойчивое выполнение действий при сопоставимой "
        "устойчивости к визуальным изменениям."
    ),
    "claim_015": (
        "Имея 20 размеченных и 1000 неразмеченных примеров, "
        "SSME оценивает accuracy со средней по задачам "
        "абсолютной ошибкой около 1,5 процентного пункта. "
        "У ближайшего базового метода эта ошибка составляет "
        "около 3,4 процентного пункта."
    ),
    "claim_016": (
        "Эксперименты с абляцией показывают, что отдельное "
        "обучение SSME-M для каждого классификатора приводит "
        "к менее точным оценкам качества, чем совместное "
        "использование нескольких классификаторов в SSME. "
        "Результат сохраняется для разных задач, метрик "
        "и размеров размеченной выборки."
    ),
    "claim_017": (
        "В сравнении архитектур PPO использование отдельного "
        "Transformer для критика обеспечивает примерно такое "
        "же вознаграждение, как общий backbone актора и критика, "
        "однако увеличивает расход VRAM на 83% — "
        "с 44,4 до 81,3 ГБ."
    ),
    "claim_026": (
        "Для MIMIC-IV при наличии 20 размеченных и 1000 "
        "неразмеченных примеров средняя по метрикам и "
        "подгруппам ошибка оценки у SSME относительно "
        "метода на размеченных данных уменьшается в 5,3 раза "
        "для пола, в 2,6 раза для расы и в 2,4 раза для возраста."
    ),
    "claim_028": (
        "При экспериментальном сравнении PPO, GRPO и DPO "
        "для дообучения OpenVLA метод PPO показывает более "
        "высокую успешность решения задачи pick-and-place, "
        "чем два других алгоритма."
    ),
    "claim_030": (
        "В экспериментах с масштабированием демонстрационных "
        "данных для supervised fine-tuning OpenVLA дальнейшее "
        "увеличение выборки после примерно 16000 траекторий "
        "не дает существенного прироста качества ни на "
        "обучающем распределении, ни на новых объектах и столах."
    )
}

def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

def format_article(source):
    paper = json.loads(
        (ROOT / source["article_path"]).read_text(encoding="utf-8")
    )

    original_ids = [b["bid"] for b in paper["blocks"]]

    for block in paper["blocks"]:
        old_text = block["text"]

        # Change whitespace formatting without changing words.
        new_text = re.sub(r"\s+", " ", old_text).strip()

        assert old_text.split() == new_text.split()

        block["text"] = new_text

        if "content_sha256" in block:
            block["content_sha256"] = hashlib.sha256(
                new_text.encode("utf-8")
            ).hexdigest()

    assert original_ids == [b["bid"] for b in paper["blocks"]]

    path = OUT / "articles" / (
        source["paper_id"] + "_format.json"
    )

    path.write_text(
        json.dumps(paper, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    return path.relative_to(ROOT).as_posix()


originals = [
    json.loads(line)
    for line in (ROOT / "data/submission/inputs.jsonl")
        .read_text(encoding="utf-8").splitlines()
    if line.strip()
]

sources = [
    row for row in originals
    if row["instance_id"] in PARAPHRASES
]

assert len(sources) == 8

variants = []
manifest = []
paraphrases = []

for source in sources:
    sid = source["instance_id"]

    paraphrase = copy.deepcopy(source)
    paraphrase["instance_id"] = sid + "_paraphrase"
    paraphrase["claim"]["text"] = PARAPHRASES[sid]

    formatted = copy.deepcopy(source)
    formatted["instance_id"] = sid + "_format"
    formatted["article_path"] = format_article(source)

    paraphrases.append(paraphrase)

    for variant, transformation in [
        (paraphrase, "claim_paraphrase"),
        (formatted, "article_format")
    ]:
        variants.append(variant)
        manifest.append({
            "source_instance_id": sid,
            "variant_instance_id": variant["instance_id"],
            "transformation": transformation,
            "semantic_equivalence_checked": False,
            "checked_by": ""
        })

write_jsonl(OUT / "sources_p3.jsonl", sources)
write_jsonl(OUT / "paraphrases_p3.jsonl", paraphrases)
write_jsonl(OUT / "inputs.jsonl", variants)
write_jsonl(OUT / "manifest.jsonl", manifest)

print("Source claims:", len(sources))
print("Paraphrases:", len(paraphrases))
print("Formatting variants:", len(variants) - len(paraphrases))
print("Total variants:", len(variants))
