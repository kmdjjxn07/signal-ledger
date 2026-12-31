// 참고 시세 불러오기: 로딩·오류·권한 없음·연결 필요 상태를 각각 표시한다.
(function () {
  const box = document.querySelector("[data-quote-code]");
  if (!box) return;
  const btn = box.querySelector("button");
  const body = box.querySelector(".quote-body");
  btn.addEventListener("click", async () => {
    box.dataset.state = "loading";
    body.textContent = "";
    try {
      const res = await fetch(`/api/quote/${encodeURIComponent(box.dataset.quoteCode)}`, { credentials: "same-origin" });
      if (res.status === 401) { box.dataset.state = "denied"; body.textContent = "로그인이 만료되었습니다. 다시 로그인하세요."; return; }
      if (!res.ok) { box.dataset.state = "error"; body.textContent = `오류 (HTTP ${res.status})`; return; }
      const d = await res.json();
      box.dataset.state = d.status;
      if (d.status !== "ok") {
        body.textContent = d.status === "not_configured" ? `연결 필요 — ${d.detail}` : `${d.status} — ${d.detail}`;
        return;
      }
      const lines = [
        `참고 가격: ${d.price !== null ? d.price.toLocaleString("ko-KR") + "원" : "확인 안 됨"} (B등급, 공식 평가 아님)`,
        `원자료 기준시각: ${d.source_time ?? "없음"} · 수신: ${d.received_at}`,
        `장 상태 ${d.market_status ?? "?"} · 세션 ${d.session_type ?? "?"} · 거래소 ${d.exchange ?? "?"}`,
        d.eligible_for_paper_fill ? "모의체결 근거 적격" : `모의체결 근거 부적격: ${d.ineligible_reason}`,
      ];
      body.textContent = lines.join("\n");
    } catch (e) {
      box.dataset.state = "error";
      body.textContent = "네트워크 오류로 불러오지 못했습니다.";
    }
  });
})();

// 공개 사이트 '새 실험 등록': 입력값으로 inbox/ 제출 파일을 미리 채운 GitHub '새 파일' 화면을 연다.
// 저장(Commit)은 저장소에 쓸 권한이 있는 사람만 할 수 있으므로 여기에는 토큰·비밀값이 없다.
(function () {
  const box = document.querySelector("[data-gh-register]");
  if (!box) return;
  const repo = box.dataset.repo;
  const branch = box.dataset.branch || "main";
  const link = box.querySelector("[data-gh-register-link]");
  const msg = box.querySelector("[data-gh-register-msg]");
  const field = (n) => box.querySelector(`input[name="${n}"]`);
  const posInt = (v) => {
    const s = String(v).replace(/[,\s원]/g, "");
    return /^[1-9][0-9]*$/.test(s) ? Number(s) : null;
  };
  const kstStamp = () => {
    const d = new Date(Date.now() + 9 * 3600 * 1000).toISOString(); // 2026-12-29T02:20:48.123Z (KST 값)
    return `${d.slice(0, 4)}${d.slice(5, 7)}${d.slice(8, 10)}-${d.slice(11, 13)}${d.slice(14, 16)}${d.slice(17, 19)}-${d.slice(20, 23)}000`;
  };
  const kstIso = () => new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 19) + "+09:00";

  function check() {
    const name = field("name").value.trim();
    const capital = posInt(field("initial_capital").value);
    const days = posInt(field("duration_trading_days").value);
    if (!name || name.length > 100) return { error: "실험 이름(1~100자)을 적어 주세요." };
    if (capital === null) return { error: "가상 자본은 1 이상의 숫자로 적어 주세요(예: 1000000)." };
    if (days === null) return { error: "운용 기간은 1 이상의 거래일 수로 적어 주세요(예: 20)." };
    return { name, capital, days };
  }

  function refresh() {
    const r = check();
    if (r.error) {
      msg.textContent = r.error;
      link.setAttribute("aria-disabled", "true");
      return null;
    }
    msg.textContent = `${r.name} · 가상 자본 ${r.capital.toLocaleString("ko-KR")}원 · ${r.days}거래일`;
    link.removeAttribute("aria-disabled");
    return r;
  }

  box.addEventListener("input", refresh);
  refresh();
  link.addEventListener("click", (ev) => {
    const r = refresh();
    if (!r) { ev.preventDefault(); field("name").focus(); return; }
    const rand = Math.floor(Math.random() * 0x10000).toString(16).padStart(4, "0");
    const filename = `inbox/${kstStamp()}-${rand}-experiment-register.json`;
    const body = JSON.stringify({
      commands: [{ kind: "experiment.register",
                   payload: { name: r.name, initial_capital: r.capital, duration_trading_days: r.days } }],
      submitted_at: kstIso(),
      submitted_via: "public-site",
    }, null, 2) + "\n";
    const url = `https://github.com/${repo}/new/${encodeURIComponent(branch)}` +
      `?filename=${encodeURIComponent(filename)}&value=${encodeURIComponent(body)}`;
    link.href = url; // 기본 동작(새 탭 열기)이 바뀐 주소로 진행된다
  });
})();
