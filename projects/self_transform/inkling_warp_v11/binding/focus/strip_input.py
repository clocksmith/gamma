"""Only expose public inputs to the rewrite."""
import json
for row in json.load(open('data.json')):
    if row['split']=='val':
        print(json.dumps({k:row[k] for k in ('id','task','text')}))
