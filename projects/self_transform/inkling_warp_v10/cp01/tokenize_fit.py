from tokenizers import Tokenizer
from pathlib import Path
import os,json
tok=Tokenizer.from_file(str(Path(os.environ['MODEL'])/'tokenizer.json'))
def encode(system,text):
    return tok.encode(f"<|message_system|><|content_text|>{system}<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>{text}<|end_message|><|message_model|><|content_text|>").ids
out={}
for name in ['missing','time']:
    group=[r for r in json.load(open('cases.json')) if r['t']==name and r['part']=='fit']
    out[name]=[[encode(r['system'],r['text']) for r in group],[int(r['gold']=='YES') for r in group]]
for name,prompt in json.load(open('cp01/tasks.json')).items():
    group=[r for r in json.load(open('cp01/data.json')) if r['task']==name and r['split']=='fit'][:8]
    out[name]=[[encode(prompt+' Reply YES or NO.',r['text']) for r in group],[int(r['gold']=='YES') for r in group]]
print(json.dumps(out))
