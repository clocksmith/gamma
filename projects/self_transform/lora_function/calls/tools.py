"""The tools of the screen, their list for the prompt, and the solved examples. Written from Reploid's tool files at SOURCE.

An argument is (name, type, default or REQUIRED or None, what it does, other names that the tool's code also accepts).
None means that leaving the argument out has its own meaning. The other names count as right but are not shown in the list.
Left out: CreateTool (its argument is a program) and RunGEPA (its arguments are task sets and settings objects). DopplerOptimize's
"run" action is left out for the same reason. QUIET holds arguments that the lists do not show and that the checker still knows, so that
repeating one of their defaults is not a mistake. Two reviewers checked the table against Reploid's code.
"""
import json

SOURCE = 'f293d3efdab1d8b623f36f3b3ba4f10c759daecf'  # clocksmith/reploid
REQUIRED = object()
PATHS = {'path', 'source', 'target', 'candidatePath', 'targetPath', 'evidencePath'}

TOOLS = [
    ('ReadFile', 'Read a file, or a window of it by lines or by bytes, not both. A folder path returns a listing.', [
        ('path', 'text', REQUIRED, 'file to read; opfs:/ in front means the OPFS store', ('file',)),
        ('backend', 'text', 'vfs', 'vfs or opfs', ()),
        ('mode', 'text', 'text', 'text or binary', ()),
        ('maxBytes', 'number', None, 'most bytes to read', ()),
        ('offset', 'number', None, 'first byte of a byte window', ()),
        ('length', 'number', None, 'bytes in the window', ()),
        ('startLine', 'number', None, 'first line, counted from 1', ()),
        ('endLine', 'number', None, 'last line, included', ())]),
    ('WriteFile', 'Write text to a file under /shadow, /artifacts or /cycles.', [
        ('path', 'text', REQUIRED, 'file to write; opfs:/ in front means the OPFS store', ('file',)),
        ('content', 'text', REQUIRED, 'the whole new text', ()),
        ('backend', 'text', 'vfs', 'vfs or opfs', ()),
        ('overwrite', 'true/false', True, 'replace the file if it exists', ())]),
    ('EditFile', 'Find and replace literal text in a file under /shadow, /artifacts or /cycles.', [
        ('path', 'text', REQUIRED, 'file to edit', ('file',)),
        ('patch', 'list', None, 'edits in order, each {"find": text, "replace": text, "count": times, default 1, 0 for all}', ()),
        ('content', 'text', None, 'whole new text, in place of patch', ()),
        ('backend', 'text', 'vfs', 'vfs or opfs', ()),
        ('create', 'true/false', False, 'make the file if it is missing', ())]),
    ('ListFiles', 'List a folder.', [
        ('path', 'text', '/', 'folder', ('directory', 'dir')),
        ('long', 'true/false', False, 'show size and date', ()),
        ('recursive', 'true/false', False, 'include everything below', ())]),
    ('Grep', 'Search inside files with a regular expression.', [
        ('pattern', 'text', REQUIRED, 'the expression', ()),
        ('path', 'text', '/', 'folder to search', ()),
        ('recursive', 'true/false', True, 'search below the folder', ()),
        ('ignoreCase', 'true/false', False, 'ignore upper and lower case', ())]),
    ('Find', 'Find files by name, in a folder and everything below it.', [
        ('path', 'text', '/', 'where to start', ()),
        ('name', 'text', None, 'any part of the name, * and ? allowed; case does not matter', ())]),
    ('Head', 'Show the first lines of a file.', [
        ('path', 'text', REQUIRED, 'file', ()),
        ('lines', 'number', 10, 'how many', ())]),
    ('Tail', 'Show the last lines of a file.', [
        ('path', 'text', REQUIRED, 'file', ()),
        ('lines', 'number', 10, 'how many', ())]),
    ('FileOutline', 'Show the functions, imports and exports of a source file without its text.', [
        ('path', 'text', REQUIRED, 'file', ())]),
    ('MakeDirectory', 'Make a folder under /shadow, /artifacts or /cycles.', [
        ('path', 'text', REQUIRED, 'folder', ('directory', 'dir')),
        ('overwrite', 'true/false', False, 'write the marker again if the folder exists', ())]),
    ('CopyFile', 'Copy a file. The copy goes under /shadow, /artifacts or /cycles.', [
        ('source', 'text', REQUIRED, 'from', ('from', 'src')),
        ('target', 'text', REQUIRED, 'to', ('to', 'dest', 'path')),
        ('overwrite', 'true/false', True, 'replace an existing target', ())]),
    ('MoveFile', 'Move or rename a file within /shadow, /artifacts and /cycles.', [
        ('source', 'text', REQUIRED, 'from', ('from', 'src')),
        ('target', 'text', REQUIRED, 'to', ('to', 'dest', 'path')),
        ('overwrite', 'true/false', True, 'replace an existing target', ())]),
    ('DeleteFile', 'Delete a file or a folder under /shadow, /artifacts or /cycles.', [
        ('path', 'text', REQUIRED, 'what to delete', ('file',)),
        ('recursive', 'true/false', False, 'needed for a folder and all it holds', ())]),
    ('Promote', 'Copy a checked candidate from /shadow into /self.', [
        ('candidatePath', 'text', REQUIRED, 'candidate under /shadow', ('source', 'sourcePath', 'from', 'src', 'candidate', 'path')),
        ('targetPath', 'text', REQUIRED, 'where it goes under /self', ('target', 'destination', 'dest', 'to')),
        ('evidencePath', 'text', REQUIRED, 'evidence file under /artifacts', ('evidence', 'proofPath', 'tracePath'))]),
    ('LoadModule', 'Reload a module under /self into the running system.', [
        ('path', 'text', REQUIRED, 'module', ()),
        ('timeoutMs', 'number', 10000, 'time limit in milliseconds', ()),
        ('force', 'true/false', False, 'reload even if it is cached', ())]),
    ('Git', 'Version control.', [
        ('command', 'text', REQUIRED, 'status, log, diff, add or commit', ()),
        ('path', 'text', None, 'file, for add and diff', ()),
        ('message', 'text', None, 'commit message', ()),
        ('limit', 'number', 10, 'entries, for log', ())]),
    ('ListTools', 'List every tool.', []),
    ('ListMemories', 'Search or list stored memories.', [
        ('query', 'text', None, 'search by meaning; without it, list all', ()),
        ('domain', 'text', None, 'only this domain, when listing', ()),
        ('limit', 'number', 10, 'most results', ())]),
    ('ListKnowledge', 'Query the knowledge graph. With no argument it gives an overview.', [
        ('entity', 'text', None, 'details of one entity', ()),
        ('subject', 'text', None, 'facts with this subject', ()),
        ('predicate', 'text', None, 'facts with this relation', ()),
        ('object', 'text', None, 'facts with this object', ()),
        ('limit', 'number', 50, 'most results', ())]),
    ('SpawnWorker', 'Start a helper agent on a task.', [
        ('task', 'text', REQUIRED, 'what it should do', ()),
        ('type', 'text', 'explore', 'explore (reads only), analyze (reads and drafts) or execute (full rights)', ()),
        ('model', 'text', None, 'fast, code or orchestrator', ()),
        ('maxIterations', 'number', None, 'most rounds of work', ())]),
    ('ListWorkers', 'List helper agents.', [
        ('includeCompleted', 'true/false', False, 'include those that have finished', ())]),
    ('AwaitWorkers', 'Wait for helper agents and return their results. Give workerIds, or all: true.', [
        ('workerIds', 'list', None, 'which ones', ()),
        ('all', 'true/false', False, 'every active one', ()),
        ('timeoutMs', 'number', 300000, 'longest wait in milliseconds', ())]),
    ('SwarmListPeers', 'List connected peers.', []),
    ('SwarmGetStatus', 'Show the state and statistics of the peer connection.', []),
    ('SwarmShareFile', 'Announce a file to connected peers.', [
        ('path', 'text', REQUIRED, 'file', ())]),
    ('SwarmRequestFile', 'Ask one peer for a file that it announced.', [
        ('peerId', 'text', REQUIRED, 'the peer', ()),
        ('path', 'text', REQUIRED, 'file, as the peer announced it', ())]),
    ('DopplerOptimize', 'Follow a search for faster model settings.', [
        ('action', 'text', REQUIRED, 'status, list, cancel or prepare-promotion', ()),
        ('runId', 'text', None, 'which run; prepare-promotion needs it, status may take it', ()),
        ('candidateId', 'text', None, 'which candidate, for prepare-promotion', ())]),
]

QUIET = {
    'ReadFile': [('binary', 'true/false', False)],
    'WriteFile': [('mode', 'text', 'text'), ('create', 'true/false', True)],
    'LoadModule': [('maxRetries', 'number', 1)],
    'SpawnWorker': [('spawnTimeoutMs', 'number', 30000), ('maxRetries', 'number', 2)],
}

# What the short list has to say beyond a tool's name, purpose and arguments.
HINTS = {
    'ReadFile': 'opfs:/ in front of a path means the OPFS store; mode is text or binary; offset and length count bytes; lines count from 1, endLine included',
    'EditFile': 'patch is [{"find": text, "replace": text, "count": times, default 1, 0 for all}]; content replaces everything',
    'ListFiles': 'long shows size and date', 'Find': 'name is any part of the name, * and ? allowed',
    'Git': 'command is status, log, diff, add or commit', 'ListMemories': 'query searches by meaning',
    'SpawnWorker': 'type is explore (reads only), analyze (reads and drafts) or execute (full rights); model is fast, code or orchestrator; maxIterations caps the rounds',
    'DopplerOptimize': 'action is status, list, cancel or prepare-promotion',
}

FORM = """You control Reploid, a workspace in the browser with its own file system. Carry out each request with tool calls and write nothing else. Write the calls in the order they should run, in this form:

REPLOID/0

TOOL: NameOfTool
argument: value

TOOL: NameOfNextTool
argument: value

Write a list or an object as JSON on one line. For text of several lines, write argument <<EOF, then the text, then EOF on its own line. Leave out an argument when its default is what the request needs."""

# A request, a short thought that only the arm that thinks is shown, and the calls.
EXAMPLES = [
    ('Show me lines 40 to 75 of /core/vfs.js.', 'A range of lines in one file: ReadFile with startLine and endLine.', [('ReadFile', dict(path='/core/vfs.js', startLine=40, endLine=75))]),
    ('In /shadow/ui/panel.js swap every "colour" for "color", then tell me who is connected to the swarm.',
     'Two calls in order. Every match means count 0 in the edit. The connected peers need no argument.',
     [('EditFile', dict(path='/shadow/ui/panel.js', patch=[dict(find='colour', replace='color', count=0)])), ('SwarmListPeers', {})]),
    ('Get a read-only helper going on this: "List the modules that import the event bus". Give it at most 6 rounds.',
     'Read-only is the default type, so the task and the limit are enough.',
     [('SpawnWorker', dict(task='List the modules that import the event bus', maxIterations=6))]),
]


def listing():
    """The full list: each tool, then one line for each argument with its default and meaning."""
    lines = []
    for name, what, args in TOOLS:
        lines.append(f'{name}: {what}')
        for key, kind, default, does, _ in args:
            note = 'required' if default is REQUIRED else 'optional' if default is None else 'default ' + json.dumps(default)
            lines.append(f'  {key} ({kind}, {note}): {does}')
    return '\n'.join(lines)


def short():
    """The short list, one line for each tool. It fits inside the 1,024 tokens that most of the model's blocks can see."""
    lines = ['An argument followed by = has that default, and one followed by ? is optional. The rest are required. Only files under /shadow, /artifacts and /cycles can be changed.']
    for name, what, args in TOOLS:
        what = what.replace(' The copy goes under /shadow, /artifacts or /cycles.', '').replace(' under /shadow, /artifacts or /cycles', '').replace(' within /shadow, /artifacts and /cycles', '')
        inside = ', '.join(key if default is REQUIRED else key + '?' if default is None else f'{key}={json.dumps(default)}' for key, _, default, _, _ in args)
        lines.append(f'{name}({inside}): ' + (f'{what[:-1]}; {HINTS[name]}.' if name in HINTS else what))
    return '\n'.join(lines)


def written(calls):
    """The calls as Reploid's own form."""
    parts = ['REPLOID/0']
    for name, args in calls:
        lines = ['TOOL: ' + name]
        for key, value in args.items():
            if isinstance(value, str) and '\n' in value:
                lines += [key + ' <<EOF', value, 'EOF']
            else:
                lines.append(f'{key}: {value if isinstance(value, str) else json.dumps(value)}')
        parts.append('\n'.join(lines))
    return '\n\n'.join(parts)


def table():
    """What the checker needs, as plain JSON."""
    out = {name: {key: dict(kind=kind, required=default is REQUIRED, default=None if default is REQUIRED else default, also=list(also), path=key in PATHS)
                  for key, kind, default, _, also in args} for name, _, args in TOOLS}
    for name, extra in QUIET.items():
        out[name].update({key: dict(kind=kind, required=False, default=default, also=[], path=False) for key, kind, default in extra})
    return dict(source=SOURCE, tools=out)


if __name__ == '__main__':
    print(json.dumps(table(), indent=1))
