"""One fixed context-selection policy followed by one LLM call."""
from .context import select_context
from .verification import verify_claim


def annotate_baseline(instance, paper, client, log_dir, strategy='full', max_context_chars=300000, top_k=40):
    blocks, info = select_context(paper, instance['claim']['text'], strategy, max_context_chars, top_k)
    return verify_claim(instance, paper, [b['bid'] for b in blocks], client, log_dir,
                        context_info=info, stage='baseline')
