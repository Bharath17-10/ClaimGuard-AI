function App() {
  return (
    <main className="app-shell">
      <header className="brand">
        <span className="brand-mark" aria-hidden="true">
          CG
        </span>
        <div>
          <p className="eyebrow">CLAIMS OPERATIONS</p>
          <h1>ClaimGuard AI</h1>
        </div>
      </header>
      <section className="welcome-card" aria-labelledby="welcome-title">
        <p className="eyebrow">WORKSPACE</p>
        <h2 id="welcome-title">Claim review workspace</h2>
        <p>
          Claim intake and supervisor review will be connected to the backend in
          the frontend implementation step.
        </p>
      </section>
    </main>
  );
}

export default App;
