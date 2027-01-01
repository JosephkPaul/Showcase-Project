// Many people work at the same time, and then a stranger guesses passwords.
// Start the system. Then, in the folder of the project:
//   docker run --rm --network host --volume "$PWD/deploy:/deploy" grafana/k6:2.4.0 run /deploy/crowd.js
// "--env PEOPLE=1000" in front of "grafana/k6" looks for the limit.

import { check, sleep } from "k6";
import http from "k6/http";

const PAGE = "http://127.0.0.1:3000/api";

export const options = {
  scenarios: {
    people: { executor: "constant-vus", exec: "work", vus: Number(__ENV.PEOPLE || 200), duration: "40s" },
    stranger: { executor: "constant-vus", exec: "guess", vus: 100, startTime: "10s", duration: "25s" },
  },
  thresholds: {
    checks: ["rate>0.999"],
    "http_req_duration{scenario:people}": ["p(95)<500"],
  },
};

/** One person signs in, and all others borrow the cookies. Here, only the work counts. */
export function setup() {
  http.get(`${PAGE}/session`);
  const proof = http.cookieJar().cookiesForURL(PAGE)["XSRF-TOKEN"][0];
  const person = { username: "investigator", password: "local-dev-only" };
  const answer = http.post(`${PAGE}/login`, person, { headers: { "X-XSRF-TOKEN": proof } });
  check(answer, { "signed in": ({ status }) => status === 204 });
  const all = http.cookieJar().cookiesForURL(PAGE);
  return { proof, cookies: Object.keys(all).map((name) => `${name}=${all[name][0]}`).join("; ") };
}

/** Looks at the list, thinks for a moment, opens a case and reads it. */
export function work({ cookies }) {
  const headers = { Cookie: cookies };
  const list = http.get(`${PAGE}/cases`, { headers });
  if (!check(list, { "the list comes": ({ status }) => status === 200 })) return;
  sleep(1 + 2 * Math.random());
  const cases = list.json();
  const { id } = cases[Math.floor(cases.length * Math.random())];
  const one = http.get(`${PAGE}/cases/${id}`, { headers });
  check(one, { "the case comes": ({ status }) => status === 200 });
  sleep(1 + 2 * Math.random());
}

export function guess({ proof }) {
  const headers = { Cookie: `XSRF-TOKEN=${proof}`, "X-XSRF-TOKEN": proof };
  const person = { username: "investigator", password: `guess ${__VU}-${__ITER}` };
  const { status } = http.post(`${PAGE}/login`, person, { headers });
  check(status, { "a guess is refused": () => status === 401 || status === 429 });
  sleep(0.1);
}
