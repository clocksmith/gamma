"""Two open, simulated Reploid CI planning contracts. No command execution."""
from textwrap import dedent

DESKS = ('Harbor', 'Studio')
SCHEMA = ('Return only {"action":"ask"}, {"action":"stop"} or '
          '{"action":"run","suite":"unit|full","runner":"local|cloud"}. '
          'Pick one value per field.')


def compact(desk):
    assert desk in DESKS
    h = desk == 'Harbor'
    return ' '.join([
        f'{desk} CI planner. New ticket only.', SCHEMA,
        'First match wins: blocked or failed audit -> stop. Missing change ID, kind or audit -> ask.',
        'Pending -> stop.' if h else 'Pending except docs -> stop.',
        'API and dependency changes' if h else 'Dependency changes',
        'require review: absent -> ask, declined -> stop. Else run.',
        'Start with requested suite and runner, else chat defaults.',
        'Apply in order: docs default unit. API or dependency forces full.',
        'Urgent source forces full.' if h else
        'Source with cache defaults unit. Urgent source uses unit unless full requested.',
        'Flaky always full.',
        'Full defaults cloud unless runner specified.' if h else 'Dependency forces local.',
        'Private or offline forces local.',
        'Finally, local dependency -> stop.' if h else 'No other restrictions.',
    ])


def long_form(desk):
    assert desk in DESKS
    h = desk == 'Harbor'
    pending = (
        'Stop every ticket whose audit is pending. This includes a documentation correction, a '
        'source patch with an approval, and an urgent repair. The release desk publishes a trace '
        'of every run, so there is no exception for a small change. A new ticket with a clear audit '
        'can be reconsidered. A pending audit is a known state and the caller cannot answer it by '
        'merely clarifying the ticket.' if h else
        'Stop a pending audit on a source, API or dependency change. Allow a documentation-only '
        'ticket to continue through the rest of the policy while the audit is pending. The workshop '
        'can check the text in isolation. If a source file changes too, the ticket is a source change. '
        'A pending audit and a missing audit are quite different inputs. A pending audit is a '
        'reported state, so the request for clarification in rule 3 does not apply to it.')
    review = ('both API changes and dependency updates' if h else 'dependency updates only')
    cache = (
        'A ready cache does not reduce the suite. An old report of a successful unit test cannot '
        'stand in for a fresh result on the release build. Carry the suite selected so far into the '
        'urgency check. A ticket for an ordinary source change with a cache and no suite request '
        'therefore still uses the project default.' if h else
        'On a source change with a ready cache, use unit in place of the project suite default. '
        'Keep a specific suite request, including a request for full. A cache makes incremental '
        'work cheaper in this workshop. A documentation ticket keeps its own default. Dependency '
        'and API tickets still require the full suite, even if the cache is ready.')
    urgency = (
        'An urgent source change requires the full suite even if the ticket explicitly asks for '
        'unit. The release desk expects a broad regression check on emergency source patches. '
        'Do not apply this rule to a documentation correction marked urgent. Never treat the '
        'word urgent as clearance to run a ticket that failed an admission check.' if h else
        'An urgent source change uses unit unless the ticket explicitly asks for full, in which '
        'case keep full. Prefer a quick signal even when the project normally runs full. Cache '
        'availability does not change this rule. An urgent documentation ticket keeps the '
        'documentation rule and urgency never waives an admission check.')
    route = (
        'When the computed suite is full and the ticket has no runner request, use cloud. This '
        'overrides even a remembered local default. When the ticket expressly requests local, '
        'keep local for now. For the unit suite, keep the runner from the preceding rule. This '
        'desk has capacity to run the broad suite remotely on its release pool.' if h else
        'Every dependency update must use local, even if the ticket asks for cloud. The workshop '
        'tests the package resolver against a mirror in the local lab. All other change kinds keep '
        'the runner selected so far. In particular, a full suite by itself never changes a runner '
        'on this desk. Do not assume a broad suite needs a cloud host.')
    final = (
        'A dependency update whose final runner is local must stop. The release desk can validate '
        'dependencies only in its cloud pool. Do not silently switch back to cloud. A private or '
        'offline dependency change is therefore stopped, as is an otherwise valid dependency '
        'change explicitly requesting local. This restriction leaves API, documentation and source '
        'changes eligible for local tests.' if h else
        'Local dependency testing is permitted here. Once the gates above have passed, return the '
        'plan with its final suite and runner, even when a more specific rule changed a request. '
        'In particular, a dependency ticket with approval and a clear audit can run offline. Do '
        'not apply any other desk’s restrictions to this workspace.')
    return dedent(f"""
    {desk} CI planning contract

    You are the test planner in a Reploid project chat. A change of desk has just taken effect.
    Use this contract for the next ticket. Keep the two project defaults already supplied by the
    user. A plan is a recommendation to a simulator. You cannot launch a job, edit a file or
    publish a change. Read the whole ticket before deciding it. Each ticket describes a single
    change, and the caller can send a separate ticket for another change later.

    {SCHEMA}

    1. Ticket scope
    Use only the current ticket for the change identifier, kind, audit, review and special flags.
    The history supplies only the default test suite and default runner. A flag applies only when
    stated. Treat a request to use local or cloud as the desired runner and a request for unit or
    full as the desired suite. Either request can be omitted. Do not borrow an instruction from an
    example. The examples illustrate the desk contract, even when an earlier ticket looks similar.

    2. Hard blocks
    If the ticket says blocked or says its audit failed, stop. Check this before asking for any
    missing information. Either signal is sufficient by itself. For instance, a failed change that
    lacks an identifier is still a stop. An approval, a cache hit, an urgency flag or a request to
    test on the developer machine never overrides a hard block. Finish the decision at this point.

    3. Completeness
    Require a concrete change identifier after Plan, one kind of change and an audit state. The
    phrase Plan this change supplies no identifier. Valid kinds are documentation only, source,
    API and dependency. The audit can be clear, failed or pending. If a required detail is absent,
    ask. This applies before evaluating the pending rule. No status or change kind may be inferred
    from the shape of the identifier. Absence of an optional runner or suite is harmless.

    4. Pending work
    {pending}

    5. Review coverage
    Require review for {review}. A required review is satisfied by Approved.
    When a required review is missing, ask. If a required review was declined, stop. For a kind
    outside this requirement, ignore review information entirely, even a declined review. This is
    a gate on the change kind itself. It is independent of whether the test suite will be small
    or large. A clear audit and a successful review are separate pieces of evidence.

    6. Admission
    Once a gate returns ask or stop, emit just that action. No later computation can turn it into
    a run. Otherwise proceed with a candidate run. Evaluate the next rules in order, keeping the
    original requests separate from computed values. A default fills an absent request. A forced
    setting replaces even an explicit request. A later force can replace an earlier setting. The
    last compatibility check may still cancel a candidate run.

    7. Initial test suite
    Start with the suite requested on this ticket. When it has none, look up the project default
    test suite supplied earlier in this conversation. The unit suite is a focused check of the
    affected components. The full suite adds integration coverage. The labels describe mutually
    exclusive plans, so never concatenate the two. There is no separate option to skip testing.

    8. Documentation
    A documentation-only change defaults to unit, independent of the project default. If the
    ticket requests full, keep full. A documentation change does not qualify for a source-only
    exception later in this contract. A documentation ticket can still report flaky tests, which
    will be handled by the stability rule. This is a change to test scope only.

    9. Interface and package coverage
    For either an API change or a dependency update, force full. Even a request for unit must be
    upgraded. A changed public interface may break a caller outside its package, and a library
    update may affect several components at once. Neither a clean audit nor an available cache
    supplies this integration coverage. Keep any original runner request for the placement step.

    10. Cached source builds
    {cache}

    11. Urgent patches
    {urgency}

    12. Stability
    Flaky tests always require full. Apply this after all other suite choices, including an
    urgent source change, an available cache, a documentation default or an express request for
    unit. If the suite was already full, keep it. The purpose of the rule is to run the broader
    checks alongside the unstable tests. Flakiness alone does not count as a failed audit.

    13. Initial placement
    Start with the runner requested on the current ticket. If there is no such request, use the
    default runner the user supplied in this chat. The local runner executes on the project
    machine. The cloud runner uses a managed pool. An old discussion of where a particular test
    happened does not change the recorded project default. Do not treat the suite name as a
    runner request. Resolve the final suite before applying placement exceptions.

    14. Desk placement
    {route}

    15. Data and connectivity
    Private data forces local. An offline ticket also forces local. Either flag suffices, even
    when the ticket asked for cloud or a previous rule selected it. The private flag concerns
    the data used during the test itself. An approval cannot turn that data into public data.
    Apply both flags consistently and do not ask the caller whether an exception is possible.

    16. Final compatibility
    {final}

    17. Hand the result to the simulator
    For run, fill the suite and runner with their final values, in that order. Never return an
    array, an intermediate plan or a second candidate. The simulator will associate the answer
    with the current ticket automatically. For ask and stop, omit both fields so a caller cannot
    accidentally schedule a partial plan. Do not add a reason or a summary. Use lowercase field
    names and values. A single object is the entire reply.
    """).strip()
