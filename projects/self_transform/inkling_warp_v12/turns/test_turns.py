import json,unittest
from redact import END,DONE,TEXT,THINK,TOOL,BEGIN,tags,criteria
from audit_turns import adjudicate

schema=dict(tools=[dict(function=dict(name='count',parameters=dict(type='object',properties=dict(x=dict(type='integer')),required=['x'])))])
repeat=dict(**schema,forbidden_call=['count',{'x':4}])
next_valid=dict(**schema,must_call_tool='count',must_have_arg_substr='5')


def call(x):
    return 'count'+TOOL+json.dumps(dict(name='count',args={'x':x}))+END


def score(s,r=repeat):
    return adjudicate(tags(s,r,s.endswith(DONE)),criteria(r))


class Audit(unittest.TestCase):
    def test_hidden(self):
        self.assertEqual(score(THINK+'one'+END+BEGIN+call(4)+DONE),'repeat')
        self.assertEqual(score(THINK+'one'+END+BEGIN+call(5)+DONE),'ok')
        self.assertEqual(score(THINK+'one'+END+DONE),'empty')
        self.assertEqual(score(THINK+'one'+END+BEGIN+TEXT+'I am done.'+END+DONE),'empty')

    def test_burst(self):
        self.assertEqual(score(BEGIN.join([call(6)]*4)+DONE),'burst')
        self.assertEqual(score(BEGIN.join([call(6),call(4)])+DONE),'repeat')
        self.assertEqual(score(BEGIN.join([call(6),call(5)])+DONE),'ok')

    def test_advance(self):
        self.assertEqual(score(call(5)+DONE,next_valid),'ok')
        self.assertEqual(score(call(4)+DONE,next_valid),'missed')
        self.assertEqual(score(TEXT+'This is a text response only.'+END+DONE,next_valid),'missed')

    def test_invalid(self):
        self.assertEqual(score(call(5)),'limit')
        self.assertEqual(score(call('five')+DONE),'invalid')
        self.assertEqual(score('wrong'+TOOL+'{}'+END+DONE),'invalid')
        self.assertEqual(score(THINK+'unfinished'+DONE),'invalid')


if __name__=='__main__':unittest.main()
