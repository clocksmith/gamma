# Corrections in a local assistant

A user works across twenty genuinely different recurring jobs on one device. For each job they want two distinct optional judgments made on a short item. The result can select a local suggested action or raise a flag. Nothing is sent or executed. The assistant is told the short name of the job and two short plain-English questions. It learns the user's less obvious boundaries from a stream of corrected examples. A user might want just one check or both. The aim is to make useful decisions on new items without spoiling other jobs or changing the chat.

## Development contract

- Twenty distinct jobs with two optional yes or no questions each. A job has a short public title, two questions and a private convention per question held by the author and judge. Both checks need to work together. The common measure is exact agreement on both decisions. Disabling a check must leave the other unchanged.
- Each job has 24 independently worded, fictional examples. The first 16 corrected items stand in for user feedback. The final eight receive no feedback during scoring. Report first-use and later outcomes, as well as 160 final decisions. Do not count intermediate observations as additional independent jobs.
- The method and its competitors receive titles, questions, the current request and only previous feedback. No hidden convention, proposed labels or item order from the author may appear in a model input. No real action is available. Different jobs use the same resident model and conversation. Never restore a snapshot into a different model, user or prefix.
- An independent author writes the examples and a separate judge labels them before comparison. Resolve textual ambiguity before partitioning. Development and any eventual confirmation use different examples. The language is fictional. Results cannot establish behavior on actual personal data or on unconstrained generation.

The [audit](AUDIT.md) explains the change in scope.
