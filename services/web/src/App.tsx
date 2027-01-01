import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { allCases, type Case, Problem, signIn, signOut, whoAmI } from "./api";
import { CaseList } from "./CaseList";
import { CasePage } from "./CasePage";

const SIGN_IN_PROBLEMS: Record<number, string> = {
  401: "Name or password is wrong",
  429: "Too many tries. Please wait a few seconds",
};

function SignIn({ onDone }: { onDone: () => void }) {
  const [problem, setProblem] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    try {
      await signIn(String(fields.get("name")), String(fields.get("password")));
      onDone();
    } catch (error) {
      const status = error instanceof Problem ? error.status : 0;
      setProblem(SIGN_IN_PROBLEMS[status] ?? "The case service does not answer");
    }
  }

  return (
    <main className="sign-in">
      <h1>Recall Radar</h1>
      <p>Early warning of vehicle defects from public driver complaints.</p>
      <form onSubmit={submit}>
        <label>
          Name
          <input name="name" autoComplete="username" required />
        </label>
        <label>
          Password
          <input name="password" type="password" autoComplete="current-password" required />
        </label>
        <button className="main">Sign in</button>
        <p role="alert">{problem}</p>
      </form>
    </main>
  );
}

const chosen = () => Number(location.hash.slice(1)) || null;

interface Props {
  person: string;
  intro: ReactNode;
  onSignOut: () => void;
}

function Workspace({ person, intro, onSignOut }: Props) {
  const [cases, setCases] = useState<Case[]>([]);
  const [open, setOpen] = useState(chosen);
  const [problem, setProblem] = useState("");
  const reload = () => allCases().then(setCases, (error: Problem) => setProblem(error.message));

  useEffect(() => {
    void reload();
    const follow = () => setOpen(chosen());
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  return (
    <>
      <header>
        <a href="#">Recall Radar</a>
        <span>{person}</span>
        {!intro && <button onClick={() => signOut().finally(onSignOut)}>Sign out</button>}
      </header>
      <div className={open ? "workspace open" : "workspace"}>
        <nav id="list" aria-label="Cases">
          <p role="alert">{problem}</p>
          <CaseList cases={cases} open={open} />
        </nav>
        <main>
          {open ? (
            <CasePage key={open} id={open} onChange={reload} />
          ) : (
            (intro ?? (
              <p className="hint">
                Choose a case. Drivers’ complaints are not verified, so a place on this list says
                “worth a look” and never “this vehicle is defective”.
              </p>
            ))
          )}
        </main>
      </div>
    </>
  );
}

/** The public demonstration has an introduction. It knows no people, so nobody signs in or out. */
export function App({ intro }: { intro?: ReactNode }) {
  const [person, setPerson] = useState<string | null>();
  const check = () => whoAmI().then(({ name }) => setPerson(name), () => setPerson(null));

  useEffect(() => void check(), []);

  if (person === undefined) return null;
  if (person === null) return <SignIn onDone={check} />;
  return <Workspace person={person} intro={intro} onSignOut={check} />;
}
