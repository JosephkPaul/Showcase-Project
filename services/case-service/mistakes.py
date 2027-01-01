"""Would the tests notice a mistake in the rules for cases?

Programs such as PIT make small mistakes in Java. But most of our rules are SQL and settings, so
these mistakes were chosen by hand. Each one is made once, in a copy, and then all tests run:

python mistakes.py        about 25 minutes, and it needs Docker, like the tests
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# What would go wrong, what stands in the file, and what stands there by mistake.
MISTAKES = """\
== Cases.java
agents replace a draft that a person is reading
- IN ('NEW', 'SENT_BACK') RETURNING
+ IN ('NEW', 'SENT_BACK', 'DRAFTED') RETURNING
agents add a draft to an opened case
- IN ('NEW', 'SENT_BACK') RETURNING
+ IN ('NEW', 'SENT_BACK', 'OPENED') RETURNING
agents add a draft to a closed case
- IN ('NEW', 'SENT_BACK') RETURNING
+ IN ('NEW', 'SENT_BACK', 'CLOSED') RETURNING
a decided case can be decided again
- AND status = 'DRAFTED' AND draft = ?
+ AND status <> 'NEW' AND draft = ?
a decision about an old draft counts
- AND status = 'DRAFTED' AND draft = ?
+ AND status = 'DRAFTED' AND draft >= ?
the list starts with the last place
- ORDER BY month DESC, place
+ ORDER BY month DESC, place DESC
the list starts with the oldest month
- ORDER BY month DESC, place
+ ORDER BY month, place
the trail is shown backwards
- WHERE case_id = ? ORDER BY id"
+ WHERE case_id = ? ORDER BY id DESC"
a case is similar to itself
- AND c.id <> mine.case_id
old drafts count as similar cases
- AND c.draft = d.number
closed cases are never similar
- c.status IN ('OPENED', 'CLOSED')
+ c.status IN ('OPENED')
undecided cases are similar
- AND c.status IN ('OPENED', 'CLOSED')
the least similar case comes first
- ORDER BY likeness DESC LIMIT 3
+ ORDER BY likeness LIMIT 3
one similar case is enough
- ORDER BY likeness DESC LIMIT 3
+ ORDER BY likeness DESC LIMIT 1
half alike is similar
- SIMILAR = 0.88
+ SIMILAR = 0.5
the first note instead of the last
- ORDER BY id DESC LIMIT 1) AS note
+ ORDER BY id LIMIT 1) AS note
no transaction
- @Service
- @Transactional
+ @Service
no line in the trail for a draft
- log(id, actor, Status.DRAFTED, number, null);
no line in the trail for a decision
- log(id, actor, decision.status, draft, note);
the trail names nobody
- .params(id, actor, action.name(), draft, note)
+ .params(id, "somebody", action.name(), draft, note)
an unknown case is a conflict
- exists ? new Conflict() : new NotFound()
+ new Conflict()
an unknown case is an error of ours
- orElseThrow(NotFound::new)
+ orElseThrow()

== CaseApi.java
a draft with fewer numbers reaches the database
- @NotNull @Size(min = 384, max = 384) List
+ @NotNull List
a note can be endless
- @NotBlank @Size(max = 2000) String
+ @NotBlank String
a note can be empty
- @NotBlank @Size(max = 2000) String
+ @Size(max = 2000) String
a draft can be empty
- @NotNull JsonNode content
+ JsonNode content

== Security.java
everybody sees the inside of the service
- "/actuator/health/**"
+ "/actuator/**"
everybody may write drafts
- DRAFTS).hasRole("AGENT")
+ DRAFTS).authenticated()
agents may decide
- "/api/cases/*/decisions").hasRole("INVESTIGATOR")
+ "/api/cases/*/decisions").authenticated()
agents may sign in as a person
- "/api/session").hasRole("INVESTIGATOR")
+ "/api/session").authenticated()
strangers may read the cases
- "/api/cases/*").authenticated()
+ "/api/cases/*").permitAll()
what we forgot is open
- .anyRequest().denyAll()
+ .anyRequest().permitAll()
another website can decide
- ignoringRequestMatchers(DRAFTS)
+ ignoringRequestMatchers(DRAFTS, "/api/cases/*/decisions")
another website can sign in
- ignoringRequestMatchers(DRAFTS)
+ ignoringRequestMatchers(DRAFTS, "/api/login")
every stranger gets a session
- .requestCache(cache -> cache.disable())
our errors blame the person
- .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
nobody can sign out
- .logoutUrl("/api/logout")
+ .logoutUrl("/api/bye")
the sign-out sends to another page
- .logoutSuccessHandler(new HttpStatusReturningLogoutSuccessHandler(HttpStatus.NO_CONTENT)))
+ )
the browser opens its own window for the password
- basic.authenticationEntryPoint(unauthorized())
+ { }

== WarningImport.java
a case follows a new year while a person works on it
- AND c.month < w.month AND c.status = 'NEW'
+ AND c.month < w.month
a case follows an older warning
- AND c.month < w.month AND c.status = 'NEW'
+ AND c.status = 'NEW'
an older list replaces a newer one
- WHERE cases.month < EXCLUDED.month
the place stays old
- place = EXCLUDED.place,
the score stays old
- score = EXCLUDED.score,
the reasons stay old
- reasons = EXCLUDED.reasons,
the complaints of the year stay old
- last_12_months = EXCLUDED.last_12_months,
the crashes stay old
- crashes = EXCLUDED.crashes,
the fires stay old
- fires = EXCLUDED.fires,
the injured stay old
- injured = EXCLUDED.injured,
a warning is written twice into the trail
- WHERE is_new

== V2__cases.sql
old reasons can be changed
- CREATE TRIGGER only_grows BEFORE UPDATE OR DELETE OR TRUNCATE ON drafts
+ CREATE TRIGGER only_grows BEFORE DELETE OR TRUNCATE ON drafts
the trail can be emptied
- CREATE TRIGGER only_grows BEFORE UPDATE OR DELETE OR TRUNCATE ON events
+ CREATE TRIGGER only_grows BEFORE UPDATE ON events
"""


def mistakes():
    file, meaning, right, wrong = "", "", [], []
    for line in [*MISTAKES.splitlines(), ""]:
        if line.startswith("- "):
            right.append(line[2:])
        elif line.startswith("+ "):
            wrong.append(line[2:])
        else:
            if right:
                yield file, meaning, "\n".join(right), "\n".join(wrong)
                right, wrong = [], []
            if line.startswith("== "):
                file = line[3:]
            else:
                meaning = line


def tests_pass(copy: Path) -> bool:
    run = subprocess.run(["mvn", "-q", "test"], cwd=copy, capture_output=True, text=True)
    if "COMPILATION ERROR" in run.stdout:
        sys.exit(run.stdout)
    return run.returncode == 0


def main():
    noticed = []
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "copy"
        shutil.copytree(Path(__file__).parent, copy, ignore=shutil.ignore_patterns("target"))
        if not tests_pass(copy):
            sys.exit("The tests fail without any mistake")
        for file, meaning, right, wrong in mistakes():
            [path] = copy.glob(f"src/main/**/{file}")
            text = path.read_text()
            if text.count(right) != 1:
                sys.exit(f"This should stand once in {file}: {right}")
            path.write_text(text.replace(right, wrong))
            noticed.append(not tests_pass(copy))
            path.write_text(text)
            print("noticed    " if noticed[-1] else "NOT NOTICED", meaning, flush=True)
    print(f"{sum(noticed)} of {len(noticed)} noticed")
    sys.exit(not all(noticed))


if __name__ == "__main__":
    main()
