import type { Case } from "./api";
import { month, otherYears, part, STATUS, vehicle } from "./words";

export function CaseList({ cases, open }: { cases: Case[]; open: number | null }) {
  if (!cases.length) return <p className="quiet">There are no warnings yet.</p>;
  const most = Math.max(...cases.map((one) => one.last_3_months));
  return (
    <>
      <h2>Warnings of {month(cases[0].month)}</h2>
      <p className="quiet">Sorted by how likely a recall is. The bars count complaints in three months.</p>
      <ol>
        {cases.map((one) => (
          <li key={one.id}>
            <a href={`#${one.id}`} aria-current={one.id === open ? "page" : undefined}>
              <span className="place">{one.place}</span>
              <span>
                <strong>{vehicle(one)}</strong>
                <span>{part(one.part)}</span>
                <small>{otherYears(one)}</small>
                {one.context.investigation && <small>The agency is already looking at it</small>}
              </span>
              <span className="count">
                {one.last_3_months}
                <i style={{ width: `${(100 * one.last_3_months) / most}%` }} />
              </span>
              <span className={`status ${one.status}`}>{STATUS[one.status]}</span>
            </a>
          </li>
        ))}
      </ol>
    </>
  );
}
