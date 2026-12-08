"""CUDA QLoRA smoke test. Not run in this environment."""
import argparse,json,os
from datasets import Dataset
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig,TrainingArguments
from peft import LoraConfig,prepare_model_for_kbit_training
from trl import SFTTrainer,SFTConfig
p=argparse.ArgumentParser();p.add_argument('--data',default='training');p.add_argument('--output',default='training/windows_adapter');p.add_argument('--steps',type=int,default=10);a=p.parse_args()
if not torch.cuda.is_available():raise SystemExit('CUDA GPU not available; aborting.')
print('GPU:',torch.cuda.get_device_name(0),'VRAM GB:',round(torch.cuda.get_device_properties(0).total_memory/1e9,2))
model_id='Qwen/Qwen2.5-1.5B-Instruct'; tokenizer=AutoTokenizer.from_pretrained(model_id)
if tokenizer.pad_token is None:tokenizer.pad_token=tokenizer.eos_token
config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16)
model=AutoModelForCausalLM.from_pretrained(model_id,quantization_config=config,device_map={'':0},torch_dtype=torch.float16)
model=prepare_model_for_kbit_training(model)
def dataset(split):
 with open(os.path.join(a.data,split+'.jsonl'),encoding='utf-8') as f: rows=[json.loads(line) for line in f if line.strip()]
 if not rows:raise ValueError(f'{split} empty')
 return Dataset.from_list([{'text':tokenizer.apply_chat_template(r['messages'],tokenize=False,add_generation_prompt=False)} for r in rows])
conf=SFTConfig(output_dir=a.output,dataset_text_field='text',max_length=512,per_device_train_batch_size=1,per_device_eval_batch_size=1,gradient_accumulation_steps=4,gradient_checkpointing=True,learning_rate=1e-4,max_steps=a.steps,logging_steps=1,eval_strategy='steps',eval_steps=5,save_strategy='steps',save_steps=10,fp16=True,report_to='none')
trainer=SFTTrainer(model=model,args=conf,train_dataset=dataset('train'),eval_dataset=dataset('valid'),peft_config=LoraConfig(r=8,lora_alpha=16,lora_dropout=0.05,target_modules=['q_proj','v_proj'],task_type='CAUSAL_LM'))
trainer.train();trainer.save_model(a.output);tokenizer.save_pretrained(a.output);print('peak_cuda_GB',torch.cuda.max_memory_allocated()/1e9)
