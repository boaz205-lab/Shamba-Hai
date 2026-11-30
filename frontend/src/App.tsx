import "./App.css";

function App() {
  return (
    <>
      <div>
        <div id="header">
          <section id="section1">
            <header>
              <strong>Shamba Hai</strong>
              <nav>Profile</nav>
            </header>
            <aside>
              <nav aria-label="Sidebar nav">
                <ul>
                  <li>
                    <a href="#section1">Home</a>
                  </li>
                  <li>
                    <a href="#section2">section2</a>
                  </li>
                  <li>
                    <a href="#section3">Settings</a>
                  </li>
                </ul>
              </nav>
            </aside>
          </section>
        </div>

        <div id="section2">
          <section>
            <h2>Section2</h2>
            <p>Body content</p>
          </section>
        </div>

        <div id="section3">
          <section>
            <h2>Section3</h2>
            <p>Body content</p>
          </section>
        </div>

        <div id="section4">
          <section>
            <h2>Section3</h2>
            <p>Body content</p>
          </section>
        </div>

        <div id="footer">
          <footer className="dashboard-footer">
            <p>&copy; 2026 Shamba Hai. All rights reserved.</p>
          </footer>
        </div>
      </div>
    </>
  );
}

export default App;
