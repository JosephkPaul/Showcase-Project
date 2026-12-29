import { useEffect, useState } from "react";

type Status = "checking" | "up" | "down";

const SERVICES = [
  { name: "Case service", job: "Cases, approvals and the audit trail", url: "/api/cases/health" },
  { name: "Agent service", job: "Runs the investigation agents", url: "/api/agents/health" },
];

const LABELS: Record<Status, string> = { checking: "Checking", up: "Running", down: "Not reachable" };

async function check(url: string): Promise<Status> {
  try {
    const response = await fetch(url);
    return response.ok ? "up" : "down";
  } catch {
    return "down";
  }
}

function ServiceRow({ name, job, url }: (typeof SERVICES)[number]) {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    let current = true;
    check(url).then((result) => current && setStatus(result));
    return () => {
      current = false;
    };
  }, [url]);

  return (
    <li>
      <div>
        <strong>{name}</strong>
        <p>{job}</p>
      </div>
      <span className={`status ${status}`}>{LABELS[status]}</span>
    </li>
  );
}

export function App() {
  return (
    <main>
      <h1>Recall Radar</h1>
      <p>Early warning of vehicle defects from public driver complaints.</p>
      <h2>System status</h2>
      <ul>
        {SERVICES.map((service) => (
          <ServiceRow key={service.name} {...service} />
        ))}
      </ul>
    </main>
  );
}
