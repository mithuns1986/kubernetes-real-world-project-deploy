import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";
const failures = new Rate("orderflow_failures");
const latency = new Trend("orderflow_api_latency");
export const options = {
  stages: [
    { duration: "2m", target: 10 },
    { duration: "5m", target: 30 },
    { duration: "2m", target: 0 }
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"],
    orderflow_failures: ["rate<0.01"]
  }
};
const base = __ENV.BASE_URL || "http://localhost:8000";
export default function () {
  const res = http.get(`${base}/api/orders`);
  const ok = check(res, { "orders API returns 200": r => r.status === 200 });
  failures.add(!ok);
  latency.add(res.timings.duration);
  sleep(1);
}
