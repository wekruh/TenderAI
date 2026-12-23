"""Qwen3 non-thinking training encoding and license attribution."""
import shutil


def encode_nonthinking(tokenizer, messages, max_len):
    prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False,
                                           add_generation_prompt=True, enable_thinking=False)
    full = tokenizer.apply_chat_template(messages, tokenize=False, enable_thinking=False)
    if not full.startswith(prompt):
        raise ValueError('Non-thinking prompt is not a prefix')
    p_ids = tokenizer(prompt, add_special_tokens=False)['input_ids']
    f_ids = tokenizer(full, add_special_tokens=False)['input_ids']
    if f_ids[:len(p_ids)] != p_ids:
        raise ValueError('Non-thinking token prefix mismatch')
    if len(f_ids) > max_len:
        return None
    return {'input_ids': f_ids, 'labels': [-100] * len(p_ids) + f_ids[len(p_ids):],
            'attention_mask': [1] * len(f_ids)}


def export_license(model_path, adapter):
    shutil.copyfile(model_path / 'LICENSE', adapter / 'LICENSE')
    (adapter / 'NOTICE').write_text(
        'Qwen3-4B by the Qwen Team, licensed under Apache License 2.0.\n'
        'TenderAI modified this model using QLoRA fine-tuning.\n', encoding='utf-8')
