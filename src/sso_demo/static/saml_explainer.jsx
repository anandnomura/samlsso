const bootstrap = JSON.parse(document.getElementById("saml-bootstrap").textContent);
const root = ReactDOM.createRoot(document.getElementById("react-root"));
const { useEffect, useLayoutEffect, useRef, useState } = React;

const RUN_MS = 900;
const VIEW_STORAGE_KEY = "sso-demo-selected-view";
const LANES = ["Browser", "Service Provider (SP)", "Identity Provider (IdP)"];
const LANE_KEYS = {
  Browser: "browser",
  "Service Provider (SP)": "sp",
  "Identity Provider (IdP)": "idp",
};

function App({ data }) {
  const { user, name_id: nameId, summary, saml_story: story, urls, animate_flow: animateFlow } = data;
  const stages = buildStages(story);
  const [view, setView] = useState(() => window.localStorage.getItem(VIEW_STORAGE_KEY) || "pipeline");
  const [completeCount, setCompleteCount] = useState(() => (user && !animateFlow ? stages.length : 0));
  const [selectedIndex, setSelectedIndex] = useState(() => (user && !animateFlow ? stages.length - 1 : 0));
  const targetCount = user ? stages.length : 0;

  useEffect(() => {
    window.localStorage.setItem(VIEW_STORAGE_KEY, view);
  }, [view]);

  useEffect(() => {
    if (!animateFlow || completeCount >= targetCount) {
      return undefined;
    }

    const timer = window.setTimeout(() => {
      React.startTransition(() => {
        setCompleteCount((current) => {
          const next = Math.min(current + 1, targetCount);
          setSelectedIndex(Math.min(next, stages.length - 1));
          return next;
        });
      });
    }, RUN_MS);

    return () => window.clearTimeout(timer);
  }, [animateFlow, completeCount, stages.length, targetCount]);

  const selected = stages[selectedIndex];

  if (!user) {
    return (
      <div className="handshake-app">
        <StyleBlock />
        <SignedOutHome urls={urls} stages={stages} />
      </div>
    );
  }

  return (
    <div className="handshake-app">
      <StyleBlock />

      <section className="hero-panel">
        <div className="hero-copy">
          <div className="hero-badge">SAML 2.0 SSO</div>
          <h1>Identity Handshake Visualizer</h1>
          <p>
            A modern, pipeline-style view of how Browser, Service Provider, and IdP coordinate to complete
            enterprise single sign-on.
          </p>
          <div className="hero-actions">
            {user ? (
              <a href={urls.logout} className="action-button action-button-danger">
                Logout
              </a>
            ) : (
              <a href={urls.login} className="action-button action-button-primary">
                Start SSO Login
              </a>
            )}
          </div>
        </div>
      </section>

      <section className="toolbar">
        <label className="provider-control">
          <span>Identity Provider</span>
          <select defaultValue="Local IdP">
            <option>Local IdP</option>
          </select>
        </label>

        {user ? (
          <div className="status-banner status-banner-success">SSO login successful. Session token established.</div>
        ) : (
          <div className="status-banner">Awaiting SSO login to start the handshake.</div>
        )}
      </section>

      <section className="view-toggle">
        <button
          type="button"
          className={view === "pipeline" ? "toggle-button toggle-button-active" : "toggle-button"}
          onClick={() => setView("pipeline")}
        >
          Pipeline View
        </button>
        <button
          type="button"
          className={view === "sequence" ? "toggle-button toggle-button-active" : "toggle-button"}
          onClick={() => setView("sequence")}
        >
          Sequence Diagram
        </button>
      </section>

      <section className="visualizer-card">
        {view === "pipeline" ? (
          <PipelineView
            stages={stages}
            completeCount={completeCount}
            selectedIndex={selectedIndex}
            onSelect={setSelectedIndex}
          />
        ) : (
          <SequenceView
            stages={stages}
            completeCount={completeCount}
            selectedIndex={selectedIndex}
            onSelect={setSelectedIndex}
          />
        )}
      </section>

      <section className="detail-card">
        <div className="detail-header">
          <div>
            <div className="detail-step-label">Step {selected.number}</div>
            <h2>{selected.title}</h2>
            <p>{selected.purpose}</p>
          </div>
          <button type="button" className="detail-close">
            Close
          </button>
        </div>

        <div className="transport-section">
          <h3>HTTP Transport</h3>
          <div className="transport-grid">
            <Field label="Method" value={selected.transport.method} />
            <Field label="Path / URL" value={selected.transport.path} />
            <Field label="Binding" value={selected.transport.binding} />
            <Field label="Query Keys" value={selected.transport.queryKeys} />
            <Field label="Form Keys" value={selected.transport.formKeys} />
          </div>
        </div>

        <div className="payload-section">
          <h3>Payload</h3>
          <pre>{JSON.stringify(selected.payload, null, 2)}</pre>
        </div>
      </section>

      {user && summary ? (
        <section className="session-card">
          <h2>Authenticated Session</h2>
          <div className="session-grid">
            <Field label="NameID" value={nameId || "n/a"} />
            <Field label="UID" value={summary.uid || "n/a"} />
            <Field label="DisplayName" value={summary.display_name || "n/a"} />
            <Field label="Email" value={summary.email || "n/a"} />
          </div>
        </section>
      ) : null}
    </div>
  );
}

function SignedOutHome({ urls, stages }) {
  const initialStep = stages[0];

  return (
    <div className="login-shell">
      <section className="login-hero">
        <div className="login-copy">
          <div className="hero-badge">SAML 2.0 SSO</div>
          <h1>Identity Handshake Visualizer</h1>
          <p>
            Sign in to watch the browser, service provider, and identity provider complete the full SSO handshake
            in sequence.
          </p>
          <div className="login-actions">
            <a href={urls.login} className="action-button action-button-primary">
              Login With Local IdP
            </a>
          </div>
        </div>

        <div className="login-steps-panel">
          <div className="login-steps-kicker">What This Demo Shows</div>
          <div className="login-explainer-list">
            <div className="login-explainer-item">
              <div className="login-explainer-title">Browser to SP handoff</div>
              <div className="login-explainer-copy">
                See how the browser hits the app first, triggers SSO, and carries the redirects between systems.
              </div>
            </div>
            <div className="login-explainer-item">
              <div className="login-explainer-title">SP and IdP responsibilities</div>
              <div className="login-explainer-copy">
                The pipeline separates what the Service Provider builds and validates from what the Identity Provider authenticates and issues.
              </div>
            </div>
            <div className="login-explainer-item">
              <div className="login-explainer-title">Transport and payload inspection</div>
              <div className="login-explainer-copy">
                After sign-in, each step exposes method, binding, query/form fields, and the payload shape used in the handshake.
              </div>
            </div>
            <div className="login-explainer-item">
              <div className="login-explainer-title">Session materialization</div>
              <div className="login-explainer-copy">
                The final state shows how validated SAML data becomes an app session and authenticated user context.
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="visualizer-card visualizer-card-preview">
        <SignedOutPipelinePreview stages={stages} />
      </section>

      <section className="detail-card detail-card-preview">
        <div className="detail-header">
          <div>
            <div className="detail-step-label">Initial Pipeline State</div>
            <h2>{initialStep.title}</h2>
            <p>The signed-out page stays static. After login, this panel auto-follows the active handshake step.</p>
          </div>
        </div>

        <div className="transport-section">
          <h3>HTTP Transport</h3>
          <div className="transport-grid">
            <Field label="Method" value={initialStep.transport.method} />
            <Field label="Path / URL" value={initialStep.transport.path} />
            <Field label="Binding" value={initialStep.transport.binding} />
            <Field label="Query Keys" value={initialStep.transport.queryKeys} />
            <Field label="Form Keys" value={initialStep.transport.formKeys} />
          </div>
        </div>
      </section>
    </div>
  );
}

function SignedOutPipelinePreview({ stages }) {
  return <PipelineView stages={stages} completeCount={stages.length} selectedIndex={0} onSelect={() => {}} previewMode />;
}

function PipelineView({ stages, completeCount, selectedIndex, onSelect, previewMode = false }) {
  const gridRef = useRef(null);
  const [layout, setLayout] = useState({ width: 0, height: 0, boxes: [] });

  useLayoutEffect(() => {
    if (!gridRef.current) {
      return undefined;
    }

    const measure = () => {
      const container = gridRef.current;
      const containerRect = container.getBoundingClientRect();
      const boxes = stages.map((_, index) => {
        const card = container.querySelector(`[data-stage-index="${index}"]`);
        if (!card) {
          return null;
        }

        const rect = card.getBoundingClientRect();
        return {
          left: rect.left - containerRect.left,
          top: rect.top - containerRect.top,
          width: rect.width,
          height: rect.height,
        };
      });

      setLayout({
        width: containerRect.width,
        height: containerRect.height,
        boxes,
      });
    };

    measure();

    const resizeObserver = new ResizeObserver(measure);
    resizeObserver.observe(gridRef.current);
    gridRef.current.querySelectorAll(".step-card").forEach((card) => resizeObserver.observe(card));
    window.addEventListener("resize", measure);

    return () => {
      resizeObserver.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [stages, completeCount]);

  return (
    <div className="pipeline-shell">
      <div className="lane-pill-row">
        {LANES.map((lane) => (
          <div key={lane} className={`lane-pill lane-pill-${LANE_KEYS[lane]}`}>
            {lane}
          </div>
        ))}
      </div>

      <div className="pipeline-grid" ref={gridRef}>
        <ConnectorSvg stages={stages} completeCount={completeCount} layout={layout} />
        {LANES.map((lane) => (
          <div key={lane} className="pipeline-lane-row">
            <div className="pipeline-lane-label">{lane}</div>
            <div className="pipeline-stage-track">
              {stages.map((stage, index) => (
                <div key={`${lane}-${stage.id}`} className="pipeline-cell">
                  {stage.lane === lane ? (
                    <StepCard
                      stage={stage}
                      state={stageState(index, completeCount, stages.length)}
                      selected={selectedIndex === index}
                      onClick={() => onSelect(index)}
                      stageIndex={index}
                      previewMode={previewMode}
                    />
                  ) : (
                    <div className="pipeline-empty" />
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="run-footer">
        {completeCount >= stages.length ? `SSO flow complete (${stages.length}/${stages.length} steps)` : `Advancing through SSO (${completeCount}/${stages.length} steps)`}
      </div>
    </div>
  );
}

function SequenceView({ stages, completeCount, selectedIndex, onSelect }) {
  return (
    <div className="sequence-shell">
      <div className="sequence-columns sequence-columns-header">
        {LANES.map((lane) => (
          <div key={lane} className="sequence-column-header">
            {lane}
          </div>
        ))}
      </div>

      <div className="sequence-grid">
        {stages.map((stage, index) => (
          <React.Fragment key={stage.id}>
            {LANES.map((lane) => (
              <div key={`${stage.id}-${lane}`} className="sequence-cell">
                {stage.lane === lane ? (
                  <StepCard
                    stage={stage}
                    state={stageState(index, completeCount, stages.length)}
                    selected={selectedIndex === index}
                    onClick={() => onSelect(index)}
                    compact={false}
                  />
                ) : (
                  <div className="sequence-placeholder" />
                )}
              </div>
            ))}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}

function StepCard({ stage, state, selected, onClick, compact = true, stageIndex = null, previewMode = false }) {
  const statusClass = previewMode ? "preview" : state;

  return (
    <button
      type="button"
      data-stage-index={stageIndex != null ? stageIndex : undefined}
      className={[
        "step-card",
        `step-card-${LANE_KEYS[stage.lane]}`,
        `step-card-${state}`,
        selected ? "step-card-selected" : "",
        compact ? "step-card-compact" : "",
      ].join(" ")}
      onClick={onClick}
    >
      <div className="step-card-top">
        <span className="step-number">Step {stage.number}</span>
        <span className={`step-status step-status-${statusClass}`} aria-hidden="true">
          {!previewMode && state === "complete" ? "\u2713" : ""}
        </span>
      </div>
      <div className="step-meta-row">
        <span className={`meta-pill meta-pill-${LANE_KEYS[stage.lane]}`}>{compactLane(stage.lane)}</span>
        <span className="meta-pill meta-pill-transport">{transportBadge(stage.transport)}</span>
      </div>
      <div className="step-title">{stage.shortTitle}</div>
      <div className="step-summary">{stage.summaryLine}</div>
      <span className="transmission-link">View Transmission</span>
    </button>
  );
}

function ConnectorSvg({ stages, completeCount, layout }) {
  if (!layout.width || !layout.height) {
    return null;
  }

  return (
    <svg
      className="connector-layer"
      viewBox={`0 0 ${layout.width} ${layout.height}`}
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {stages.slice(0, -1).map((stage, index) => {
        const currentBox = layout.boxes[index];
        const nextBox = layout.boxes[index + 1];
        if (!currentBox || !nextBox) {
          return null;
        }

        const connection = connectorGeometry(currentBox, nextBox);
        const state = connectorState(index, completeCount);
        const pathId = `flow-path-${index}`;

        return (
          <g key={stage.id}>
            <path
              id={pathId}
              className="connector-path-base"
              d={connection}
            />
            <path
              className={`connector-path connector-path-${state}`}
              d={connection}
            />
            {state === "active" ? (
              <circle className="connector-pulse connector-pulse-active" r="5">
                <animateMotion dur="1.35s" repeatCount="indefinite" rotate="auto">
                  <mpath href={`#${pathId}`} />
                </animateMotion>
              </circle>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function Field({ label, value }) {
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <div className="field-value">{stringifyValue(value)}</div>
    </div>
  );
}

function buildStages(story) {
  return story.sequence_steps.slice(0, 7).map((step) => ({
    id: `step-${step.number}`,
    number: step.number,
    title: step.title,
    shortTitle: shortLabel(step.title),
    summaryLine: step.purpose,
    purpose: step.purpose,
    lane: mapLane(step),
    payload: step.payload,
    transport: deriveTransport(step),
  }));
}

function deriveTransport(step) {
  const request = step.payload.request || {};
  const response = step.payload.response || {};
  const formFields = step.payload.form_fields || request.form_fields || {};
  const queryParams = request.query_params || {};

  return {
    method: request.method || (step.endpoint.startsWith("POST") ? "POST" : "n/a"),
    path: request.path || response.location || step.endpoint || "n/a",
    binding: step.transport || "n/a",
    queryKeys: Object.keys(queryParams).join(", ") || "n/a",
    formKeys: Object.keys(formFields).join(", ") || "n/a",
  };
}

function mapLane(step) {
  if (step.number === "1" || step.number === "7") {
    return "Browser";
  }
  if (step.number === "2" || step.number === "3" || step.number === "6") {
    return "Service Provider (SP)";
  }
  return "Identity Provider (IdP)";
}

function shortLabel(title) {
  const labels = {
    "Browser requests the app": "Login Request",
    "SP starts SAML login": "Build AuthnRequest",
    "Browser reaches the IdP": "Redirect to IdP",
    "User authenticates at the IdP": "User Authentication",
    "IdP posts the SAMLResponse to the SP": "Issue SAMLResponse",
    "SP validates and extracts identity": "Validate Assertion",
    "SP finalizes the app session": "Session Active",
  };
  return labels[title] || title;
}

function compactLane(lane) {
  if (lane === "Service Provider (SP)") return "SP";
  if (lane === "Identity Provider (IdP)") return "IdP";
  return "Browser";
}

function transportBadge(transport) {
  if (transport.method && transport.method !== "n/a") {
    return transport.method;
  }
  if (transport.binding && transport.binding !== "n/a") {
    if (transport.binding.includes("POST")) return "POST";
    if (transport.binding.includes("Redirect")) return "302";
    if (transport.binding.includes("HTTPS")) return "TLS";
  }
  return "SAML";
}

function stageState(index, completeCount, totalSteps) {
  if (index < completeCount) return "complete";
  if (index === completeCount && completeCount < totalSteps) return "active";
  return "idle";
}

function connectorState(index, completeCount) {
  if (index < completeCount - 1) return "complete";
  if (index === completeCount - 1) return "active";
  return "idle";
}

function connectorGeometry(fromBox, toBox) {
  const fromCenterY = fromBox.top + fromBox.height / 2;
  const toCenterY = toBox.top + toBox.height / 2;
  const movingRight = toBox.left >= fromBox.left;

  const startX = movingRight ? fromBox.left + fromBox.width : fromBox.left;
  const endX = movingRight ? toBox.left : toBox.left + toBox.width;
  const startY = fromCenterY;
  const endY = toCenterY;
  const curveStrength = Math.max(48, Math.abs(endX - startX) * 0.34);
  const direction = movingRight ? 1 : -1;
  const cp1X = startX + curveStrength * direction;
  const cp2X = endX - curveStrength * direction;

  return `M ${startX} ${startY} C ${cp1X} ${startY}, ${cp2X} ${endY}, ${endX} ${endY}`;
}

function stringifyValue(value) {
  if (value == null) return "n/a";
  if (Array.isArray(value)) return value.join(", ") || "n/a";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function StyleBlock() {
  return (
    <style>{`
      .handshake-app {
        padding: 18px;
        color: #1f2430;
        background:
          radial-gradient(circle at top left, rgba(109, 158, 138, 0.09), transparent 24%),
          radial-gradient(circle at top right, rgba(192, 161, 113, 0.08), transparent 22%);
      }
      .hero-panel,
      .visualizer-card,
      .detail-card,
      .session-card {
        border: 1px solid #ddd4c5;
        border-radius: 14px;
        background: #fffdf9;
        box-shadow: 0 10px 28px rgba(44, 39, 30, 0.05);
      }
      .login-shell {
        display: grid;
        gap: 14px;
      }
      .login-hero {
        display: grid;
        grid-template-columns: minmax(0, 1.1fr) minmax(420px, 0.9fr);
        gap: 18px;
        align-items: stretch;
      }
      .login-copy,
      .login-steps-panel {
        border: 1px solid #ddd4c5;
        border-radius: 14px;
        background: #fffdf9;
        box-shadow: 0 10px 28px rgba(44, 39, 30, 0.05);
      }
      .login-copy {
        padding: 26px 26px 24px;
        background:
          radial-gradient(circle at top left, rgba(113, 165, 141, 0.12), transparent 26%),
          linear-gradient(135deg, rgba(255, 255, 255, 0.98), rgba(249, 245, 238, 0.96)),
          #fffdf9;
      }
      .login-copy h1 {
        margin: 14px 0 10px;
        font-size: clamp(2.4rem, 3vw, 3.5rem);
        line-height: 0.98;
        color: #1b1714;
      }
      .login-copy p {
        margin: 0;
        max-width: 640px;
        color: #5f5d58;
        line-height: 1.55;
        font-size: 1.02rem;
      }
      .login-actions {
        margin-top: 20px;
      }
      .login-steps-panel {
        padding: 18px;
        background:
          linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(247, 249, 246, 0.96)),
          #fffdf9;
      }
      .login-steps-kicker {
        margin-bottom: 12px;
        font-size: 0.78rem;
        font-weight: 900;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        color: #5d7f6f;
      }
      .login-explainer-list {
        display: grid;
        gap: 10px;
      }
      .login-explainer-item {
        padding: 13px 14px;
        border: 1px solid #e6ddd1;
        border-radius: 12px;
        background: rgba(255, 255, 255, 0.88);
      }
      .login-explainer-title {
        margin-bottom: 5px;
        font-size: 0.98rem;
        font-weight: 800;
        color: #27221d;
      }
      .login-explainer-copy {
        color: #5d5952;
        line-height: 1.45;
        font-size: 0.92rem;
      }
      .visualizer-card-preview {
        padding: 0;
        overflow: hidden;
      }
      .hero-panel {
        padding: 20px 22px;
        margin-bottom: 12px;
        background:
          linear-gradient(135deg, rgba(255, 255, 255, 0.97), rgba(250, 246, 239, 0.95)),
          #fffdf9;
      }
      .hero-badge {
        display: inline-flex;
        align-items: center;
        padding: 4px 10px;
        border: 1px solid #d7c7ab;
        border-radius: 999px;
        background: #f7f0dd;
        color: #6d5f3c;
        font-size: 0.72rem;
        font-weight: 700;
      }
      .hero-panel h1 {
        margin: 14px 0 8px;
        font-size: clamp(2rem, 2.4vw, 2.7rem);
        color: #1b1714;
      }
      .hero-panel p {
        margin: 0;
        max-width: 760px;
        color: #5f5d58;
        line-height: 1.45;
      }
      .hero-actions {
        margin-top: 16px;
      }
      .action-button {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-width: 120px;
        padding: 10px 14px;
        border-radius: 8px;
        text-decoration: none;
        font-weight: 700;
        border: 1px solid transparent;
      }
      .action-button-primary {
        background: #165f4a;
        color: #fff;
      }
      .action-button-danger {
        background: #a22936;
        color: #fff;
      }
      .toolbar {
        display: flex;
        align-items: end;
        gap: 12px;
        flex-wrap: wrap;
        margin-bottom: 10px;
      }
      .provider-control {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 0.92rem;
      }
      .provider-control select {
        min-width: 190px;
        padding: 6px 8px;
        border: 1px solid #c8c2b8;
        border-radius: 4px;
        background: #fff;
      }
      .status-banner {
        padding: 10px 12px;
        border: 1px solid #ded7ca;
        border-radius: 8px;
        background: #faf8f2;
        color: #5f5648;
      }
      .status-banner-success {
        background: #f7eee0;
        color: #5f4a2f;
      }
      .view-toggle {
        display: flex;
        gap: 8px;
        margin-bottom: 10px;
      }
      .toggle-button {
        padding: 8px 12px;
        border: 1px solid #d2c8ba;
        border-radius: 8px;
        background: #f6f2eb;
        color: #4d4c46;
        font-weight: 600;
        cursor: pointer;
      }
      .toggle-button-active {
        background: #ece2d5;
        color: #2f2a24;
      }
      .visualizer-card {
        padding: 10px;
        background:
          linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(249, 245, 238, 0.96)),
          #fffdf9;
      }
      .lane-pill-row {
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
        margin-bottom: 10px;
      }
      .lane-pill {
        padding: 8px 12px;
        border: 1px solid #d4d8df;
        border-radius: 999px;
        background: #fafafa;
        font-size: 0.9rem;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.75);
      }
      .lane-pill-browser {
        border-color: #b9d1f2;
        background: #eef5ff;
      }
      .lane-pill-sp {
        border-color: #d5d0ea;
        background: #f7f5fe;
      }
      .lane-pill-idp {
        border-color: #d5c6f3;
        background: #f5f0ff;
      }
      .pipeline-shell {
        border: 1px solid #e7dfd3;
        border-radius: 12px;
        background: linear-gradient(90deg, rgba(246, 248, 253, 0.85) 0%, rgba(247, 245, 254, 0.85) 50%, rgba(252, 247, 239, 0.85) 100%);
        padding: 12px;
      }
      .pipeline-grid {
        position: relative;
        border: 1px solid #ede4d7;
        border-radius: 12px;
        background:
          linear-gradient(180deg, rgba(242, 248, 245, 0.45) 0 33.333%, rgba(247, 250, 255, 0.38) 33.333% 66.666%, rgba(252, 247, 239, 0.36) 66.666% 100%),
          #fffdfa;
        overflow: hidden;
      }
      .connector-layer {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        pointer-events: none;
        opacity: 0.96;
      }
      .connector-path-base,
      .connector-path {
        fill: none;
        stroke-width: 4;
        stroke-linecap: round;
        stroke-linejoin: round;
      }
      .connector-path-base {
        stroke: #e1e7e2;
        stroke-width: 6;
        opacity: 0.85;
      }
      .connector-path-complete {
        stroke: #2f9d72;
        stroke-width: 4.5;
      }
      .connector-path-active {
        stroke: #51b486;
        stroke-dasharray: 8 10;
        animation: flowDash 1.1s linear infinite;
        stroke-width: 4.5;
      }
      .connector-path-idle {
        stroke: #d8e0da;
        stroke-width: 4;
      }
      .connector-pulse {
        filter: drop-shadow(0 0 8px rgba(56, 160, 116, 0.35));
        transform-origin: center;
      }
      .connector-pulse-active {
        fill: #51b486;
        animation: pulseGlow 1.2s ease-in-out infinite;
      }
      @keyframes flowDash {
        from {
          stroke-dashoffset: 0;
        }
        to {
          stroke-dashoffset: -18;
        }
      }
      @keyframes pulseGlow {
        0%, 100% {
          filter: drop-shadow(0 0 5px rgba(81, 180, 134, 0.25));
        }
        50% {
          filter: drop-shadow(0 0 12px rgba(81, 180, 134, 0.55));
        }
      }
      @keyframes stepStatusPulse {
        0%, 100% {
          transform: scale(1);
          box-shadow: 0 0 0 3px rgba(105, 184, 146, 0.12);
        }
        50% {
          transform: scale(1.06);
          box-shadow: 0 0 0 6px rgba(105, 184, 146, 0.18);
        }
      }
      .pipeline-lane-row {
        display: grid;
        grid-template-columns: 170px 1fr;
        min-height: 104px;
        border-bottom: 1px dashed #ece3d5;
      }
      .pipeline-lane-row:last-child {
        border-bottom: 0;
      }
      .pipeline-lane-label {
        padding: 18px 14px;
        font-size: 0.92rem;
        color: #49433b;
        font-weight: 700;
      }
      .pipeline-stage-track {
        display: grid;
        grid-template-columns: repeat(7, minmax(140px, 1fr));
        gap: 8px;
        padding: 12px 12px 12px 0;
        align-items: center;
      }
      .pipeline-cell {
        min-height: 74px;
      }
      .pipeline-empty {
        width: 100%;
        height: 1px;
      }
      .run-footer {
        padding-top: 10px;
        color: #5f5648;
        font-size: 0.92rem;
      }
      .sequence-shell {
        border: 1px solid #e7dfd3;
        border-radius: 12px;
        background: linear-gradient(90deg, rgba(246, 248, 253, 0.85) 0%, rgba(247, 245, 254, 0.85) 50%, rgba(252, 247, 239, 0.85) 100%);
        padding: 12px;
      }
      .sequence-columns {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 12px;
      }
      .sequence-columns-header {
        margin-bottom: 12px;
      }
      .sequence-column-header {
        padding: 8px 10px;
        border: 1px solid #ddd4c6;
        border-radius: 8px;
        background: #fffdfa;
        text-align: center;
        font-weight: 600;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.75);
      }
      .sequence-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 12px;
      }
      .sequence-cell {
        min-height: 134px;
      }
      .sequence-placeholder {
        height: 100%;
        border-radius: 10px;
      }
      .step-card {
        width: 100%;
        padding: 11px 13px 12px;
        border-radius: 14px;
        border: 1px solid #d9d6d0;
        text-align: left;
        background: #fff;
        cursor: pointer;
        box-shadow: 0 10px 18px rgba(36, 32, 26, 0.05), inset 0 1px 0 rgba(255, 255, 255, 0.8);
        transition: border-color 160ms ease, box-shadow 180ms ease, transform 180ms ease, background 180ms ease;
        position: relative;
        overflow: hidden;
      }
      .step-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 14px 26px rgba(36, 32, 26, 0.09), inset 0 1px 0 rgba(255, 255, 255, 0.85);
      }
      .step-card::before {
        content: "";
        position: absolute;
        inset: 0 auto 0 0;
        width: 4px;
        background: rgba(255, 255, 255, 0.4);
      }
      .step-card-browser {
        background: linear-gradient(180deg, #f1f7ff, #ebf3ff);
        border-color: #c6d9f3;
      }
      .step-card-browser::before {
        background: linear-gradient(180deg, #78aee8, #3c79c9);
      }
      .step-card-sp {
        background: linear-gradient(180deg, #f4fbf7, #edf8f3);
        border-color: #c9e3d5;
      }
      .step-card-sp::before {
        background: linear-gradient(180deg, #7ebca1, #3ea57a);
      }
      .step-card-idp {
        background: linear-gradient(180deg, #f8f3ff, #f2ebff);
        border-color: #d9cdf4;
      }
      .step-card-idp::before {
        background: linear-gradient(180deg, #9f81de, #7d5bcc);
      }
      .step-card-active {
        border-color: #8fbfa8;
        box-shadow: 0 0 0 2px rgba(92, 160, 123, 0.14), 0 14px 24px rgba(60, 122, 90, 0.08);
      }
      .step-card-complete {
        border-color: #49a779;
      }
      .step-card-selected {
        box-shadow: 0 0 0 2px rgba(73, 167, 121, 0.18);
      }
      .step-card-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 7px;
      }
      .step-number {
        font-size: 0.74rem;
        color: #666157;
        font-weight: 700;
        letter-spacing: 0.03em;
      }
      .step-meta-row {
        display: flex;
        gap: 7px;
        align-items: center;
        margin-bottom: 8px;
      }
      .meta-pill {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-height: 20px;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 0.68rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        border: 1px solid rgba(0, 0, 0, 0.06);
      }
      .meta-pill-browser {
        background: rgba(86, 134, 208, 0.13);
        color: #2f65ac;
      }
      .meta-pill-sp {
        background: rgba(72, 157, 110, 0.12);
        color: #216343;
      }
      .meta-pill-idp {
        background: rgba(127, 91, 204, 0.13);
        color: #6d49b6;
      }
      .meta-pill-transport {
        background: rgba(36, 41, 48, 0.06);
        color: #4a525b;
      }
      .step-status {
        width: 20px;
        height: 20px;
        border-radius: 999px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 0.7rem;
        font-weight: 800;
        border: 1px solid #c9c2b8;
        color: transparent;
        background: transparent;
        transition: border-color 160ms ease, background 160ms ease, box-shadow 160ms ease, transform 160ms ease;
      }
      .step-status-idle {
        border-color: transparent;
        background: transparent;
      }
      .step-status-preview {
        width: 12px;
        height: 12px;
        border: 1px solid rgba(111, 121, 134, 0.3);
        background: rgba(255, 255, 255, 0.9);
      }
      .step-status-active {
        border-color: #69b892;
        background: rgba(105, 184, 146, 0.12);
        box-shadow: 0 0 0 4px rgba(105, 184, 146, 0.14);
        animation: stepStatusPulse 1.1s ease-in-out infinite;
      }
      .step-status-complete {
        border-color: #2f9d72;
        color: #fff;
        background: #2f9d72;
      }
      .step-title {
        margin-bottom: 7px;
        font-weight: 800;
        font-size: 1.02rem;
        color: #26211d;
      }
      .step-summary {
        color: #5a564f;
        font-size: 0.86rem;
        line-height: 1.42;
      }
      .step-card-compact .step-summary {
        min-height: 34px;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }
      .transmission-link {
        display: inline-flex;
        margin-top: 8px;
        padding: 5px 10px;
        border: 1px solid rgba(138, 129, 114, 0.4);
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.82);
        color: #3f433e;
        font-size: 0.78rem;
        font-weight: 700;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
      }
      .detail-card,
      .session-card {
        margin-top: 12px;
        padding: 14px;
      }
      .detail-card-preview {
        background:
          linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(247, 250, 248, 0.95)),
          #fffdf9;
      }
      .detail-header {
        display: flex;
        justify-content: space-between;
        align-items: start;
        gap: 10px;
      }
      .detail-step-label {
        font-size: 0.74rem;
        color: #767066;
        text-transform: uppercase;
        letter-spacing: 0.06em;
      }
      .detail-card h2,
      .session-card h2 {
        margin: 4px 0 6px;
        font-size: 1.5rem;
      }
      .detail-card p {
        margin: 0;
        color: #5e5a54;
      }
      .detail-close {
        padding: 6px 10px;
        border: 1px solid #d6cec1;
        border-radius: 8px;
        background: #f8f4ed;
        color: #4c473f;
      }
      .transport-section,
      .payload-section {
        margin-top: 16px;
      }
      .transport-section h3,
      .payload-section h3 {
        margin: 0 0 10px;
        font-size: 1rem;
      }
      .transport-grid,
      .session-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 10px;
      }
      .field {
        border: 1px solid #e4dccf;
        border-radius: 8px;
        padding: 10px;
        background: #fff;
      }
      .field-label {
        margin-bottom: 6px;
        font-size: 0.74rem;
        color: #7a7267;
        text-transform: uppercase;
      }
      .field-value {
        color: #24211d;
        word-break: break-word;
      }
      .payload-section pre {
        margin: 0;
        padding: 12px;
        border-radius: 8px;
        background: #111827;
        color: #eef2ff;
        overflow: auto;
        font-size: 0.82rem;
        line-height: 1.45;
      }
      @media (max-width: 1200px) {
        .login-hero {
          grid-template-columns: 1fr;
        }
        .pipeline-lane-row {
          grid-template-columns: 120px 1fr;
        }
        .pipeline-stage-track {
          grid-template-columns: repeat(7, minmax(120px, 1fr));
        }
      }
      @media (max-width: 920px) {
        .sequence-columns,
        .sequence-grid,
        .transport-grid,
        .session-grid {
          grid-template-columns: 1fr 1fr;
        }
        .preview-pipeline-row {
          grid-template-columns: 1fr;
          gap: 8px;
        }
        .preview-pipeline-track {
          grid-template-columns: repeat(4, minmax(0, 1fr));
        }
        .pipeline-lane-row {
          grid-template-columns: 1fr;
        }
        .pipeline-stage-track {
          padding: 0 12px 12px;
          grid-template-columns: repeat(2, minmax(0, 1fr));
        }
        .connector-layer {
          display: none;
        }
      }
      @media (max-width: 640px) {
        .handshake-app {
          padding: 12px;
        }
        .login-copy,
        .login-steps-panel {
          padding-left: 14px;
          padding-right: 14px;
        }
        .sequence-columns,
        .sequence-grid,
        .transport-grid,
        .session-grid {
          grid-template-columns: 1fr;
        }
        .preview-pipeline-track {
          grid-template-columns: repeat(2, minmax(0, 1fr));
        }
      }
    `}</style>
  );
}

root.render(<App data={bootstrap} />);
