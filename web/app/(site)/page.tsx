import type { CSSProperties } from "react";
import LivePricer from "@/components/landing/LivePricer";

/* type: software (site-kind software)
   deal: hero triptych, nav nav-centre, close close-word, footer footer-statement, rhythm surface-pairs,
         buttons solid, mark wordmark, ground sky, palette teal-on-paper, type geist, radius sharp
   effect: grain-gradient on the hero collage; card grounds: none fit (slot dropped)
   moments: pinned-chapters (#method)
   Every number on this page is the engine's own output or a measured figure from the repository. */

const css = (v: Record<string, string | number>) => v as CSSProperties;

const Arrow = () => (
  <svg className="m-arrow" viewBox="0 0 12 12" aria-hidden="true">
    <path className="m-arrow__stem" d="M1 6h8" /><path className="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5" />
  </svg>
);

const Tick = () => (
  <svg className="ui-term__tick" viewBox="0 0 16 16" aria-hidden="true"><path d="m3.5 8.4 2.8 2.8 6.2-6.4" /></svg>
);

const TEST_FILES: [string, number][] = [
  ["test_adversarial.py", 15], ["test_analytics.py", 7], ["test_batch.py", 34], ["test_calendar.py", 17],
  ["test_cli.py", 3], ["test_dates.py", 15], ["test_daycount.py", 18], ["test_edge_cases.py", 23],
  ["test_elasticity.py", 17], ["test_golden.py", 10], ["test_hostile.py", 4], ["test_io_and_generator.py", 6],
  ["test_properties.py", 11], ["test_quantlib_crosscheck.py", 18], ["test_schedule.py", 11],
  ["test_webapi.py", 28], ["test_webapi_batch.py", 15], ["test_yield_solver.py", 34],
];

export default function Landing() {
  return (
    <>
      <header className="nav nav--centre">
        <div className="wrap nav__bar">
          <a className="skip-link" href="#top">Skip to content</a>
          <a className="nav__logo" href="#top">bondengine</a>
          <nav className="nav__links" aria-label="Main">
            <div className="nav__item">
              <a className="nav__link" href="#engine">Engine{" "}
                <svg className="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
              </a>
              <div className="nav__menu">
                <div className="wrap grid">
                  <div className="menu-col span-3">
                    <p className="t-label">The engine</p>
                    <a href="#engine">Live pricer<span>Nine bonds, priced on a click</span></a>
                    <a href="#method">Schedule and solver<span>From term sheet to yield</span></a>
                    <a href="#checks">Test suite<span>286 tests, QuantLib cross-check</span></a>
                  </div>
                  <div className="menu-col span-3">
                    <p className="t-label">Outputs</p>
                    <a href="#method">Risk figures<span>Durations, convexity and DV01</span></a>
                    <a href="#questions">Error rows<span>A reason code for each bad row</span></a>
                  </div>
                  <div className="menu-col span-3">
                    <p className="t-label">Use it</p>
                    <a href="/test">Price a bond<span>One term sheet, every figure</span></a>
                    <a href="/batch">Price a file<span>Upload two CSVs, get the results file</span></a>
                    <a href="/docs">Docs<span>Formats, limits, error codes, CLI</span></a>
                  </div>
                </div>
              </div>
            </div>
            <div className="nav__item"><a className="nav__link" href="#method">Method</a></div>
            <div className="nav__item"><a className="nav__link" href="#checks">Checks</a></div>
            <div className="nav__item"><a className="nav__link" href="#questions">Questions</a></div>
            <div className="nav__item"><a className="nav__link" href="/docs">Docs</a></div>
          </nav>
          <div className="nav__actions">
            <a className="btn btn--primary" href="/test">Price a bond</a>
          </div>
          <button className="nav__toggle" type="button" aria-expanded="false" aria-label="Menu">
            <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
          </button>
        </div>
      </header>

      <main id="top">
        {/* HERO: triptych. The collage shows the engine's own output for one bond in three sets. */}
        <section className="hero hero--triptych" data-enter aria-labelledby="hero-h">
          <div className="wrap"><div className="hero-text grid hero__grid">
            <div className="span-3">
              <h1 id="hero-h">Bond pricer for rates desks</h1>
              <p className="hero__lead">Give it a term sheet and a yield or a clean price. It returns price, accrued, durations, convexity and DV01 to ten decimals.</p>
            </div>
            <div className="ly-collage span-6 start-4" data-fx="grain-gradient" data-fx-seed="11"
              data-fx-palette='{"bg":"#c6d3df","surface":"#d6e0e9","ink":"#25303a","accent":"#3f6a92"}'
              data-fx-params='{"speed":0.3,"grainMotion":0}'
              role="img" aria-label="bondengine output for a 5% ten-year bond: prices and cash flows at a 6.13% yield, the yield solved from a clean price of 97.125, and a batch file with its error rows">
              <div className="ly-collage__set is-on">
                <div className="ly-piece pc-card" style={css({ left: "4%", top: "6%", width: "52%" })}>
                  <span className="pc-lbl">5% 2030 · yield 6.13%</span>
                  <div className="pc-kv"><span>Clean</span><b>95.3636861411</b></div>
                  <div className="pc-kv"><span>Dirty</span><b>96.4292599116</b></div>
                  <div className="pc-kv"><span>Accrued</span><b>1.0655737705</b></div>
                  <div className="pc-kv is-key"><span>Mod. duration</span><b>4.1301653326</b></div>
                </div>
                <div className="ly-piece pc-table" style={css({ left: "38%", top: "52%", width: "58%" })}>
                  <span className="pc-lbl">Cash flows per 100</span>
                  <div className="pc-row pc-row--head"><span>Pays</span><span>Amount</span><span>PV</span></div>
                  <div className="pc-row"><span>2025-12-15</span><span>2.50</span><span>2.4570680497</span></div>
                  <div className="pc-row"><span>2026-06-15</span><span>2.50</span><span>2.3839984958</span></div>
                  <div className="pc-row"><span>2026-12-15</span><span>2.50</span><span>2.3131019219</span></div>
                </div>
                <div className="ly-piece pc-chip" style={css({ left: "62%", top: "14%", width: "34%" })}>
                  <span className="pc-lbl">DV01, 1m face</span><b>398.2687863389</b>
                </div>
              </div>
              <div className="ly-collage__set" aria-hidden="true">
                <div className="ly-piece pc-card" style={css({ left: "4%", top: "8%", width: "56%" })}>
                  <span className="pc-lbl">Quote: clean price 97.125</span>
                  <div className="pc-kv"><span>Solved yield</span><b>5.6925254577%</b></div>
                  <div className="pc-kv"><span>Accrued</span><b>1.0655737705</b></div>
                  <div className="pc-kv"><span>Dirty</span><b>98.1905737705</b></div>
                  <div className="pc-kv is-key"><span>Re-priced clean</span><b>97.1250000000</b></div>
                </div>
                <div className="ly-piece pc-chip" style={css({ left: "64%", top: "12%", width: "32%" })}>
                  <span className="pc-lbl">Newton steps</span><b>4</b>
                </div>
                <div className="ly-piece pc-table" style={css({ left: "30%", top: "58%", width: "66%" })}>
                  <span className="pc-lbl">Risk at the solved yield</span>
                  <div className="pc-row"><span>Macaulay</span><span></span><span>4.2628231898</span></div>
                  <div className="pc-row"><span>Convexity</span><span></span><span>20.5375201086</span></div>
                  <div className="pc-row"><span>Demand per bp</span><span></span><span>0.0621727481%</span></div>
                </div>
              </div>
              <div className="ly-collage__set" aria-hidden="true">
                <div className="ly-piece pc-table pc-csv" style={css({ left: "4%", top: "6%", width: "70%" })}>
                  <span className="pc-lbl">hostile_quotes.csv, priced</span>
                  <div className="pc-row"><span>H_GOOD</span><span>OK</span><span>99.9987048205</span></div>
                  <div className="pc-row"><span>H_ZERO_COUPON</span><span>OK</span><span>84.0357614154</span></div>
                  <div className="pc-row is-err"><span>H_MATURITY_BEFORE_ISSUE</span><span>Rejected</span><span>INVALID_MATURITY</span></div>
                  <div className="pc-row is-err"><span>H_FREQUENCY_ZERO</span><span>Rejected</span><span>INVALID_FREQUENCY</span></div>
                  <div className="pc-row is-err"><span>H_NOT_YET_ISSUED</span><span>Rejected</span><span>SETTLEMENT_BEFORE_ISSUE</span></div>
                </div>
                <div className="ly-piece pc-chip" style={css({ left: "52%", top: "64%", width: "44%" })}>
                  <span className="pc-lbl">55 rows in, 50 rejected</span><b>Batch finished</b>
                </div>
              </div>
            </div>
            <div className="span-3 start-10 hero__cta"><a className="btn btn--primary" href="/test">Price a bond<Arrow /></a></div>
          </div></div>
        </section>

        {/* APP-FRAME: the product itself, live. */}
        <section className="section" id="engine" aria-labelledby="engine-h">
          <div className="wrap">
            <div className="grid">
              <h2 id="engine-h" className="span-5">Nine bonds, priced live by the engine</h2>
              <p className="span-6 start-7">Pick a bond and the page sends its term sheet to the engine. Drag the yield and it prices again, to the tenth decimal. <a className="link" href="#method">See how it prices</a></p>
            </div>
            <LivePricer />
          </div>
        </section>

        {/* PINNED-CHAPTERS: three steps of one quote, each with a window of the engine's numbers. */}
        <section className="section" id="method" style={css({ "--h": 2 })} data-moment="pinned-chapters" aria-labelledby="method-h">
          <div className="wrap mo-pc__grid">
            <div className="mo-pc__text">
              <h2 id="method-h">How a quote becomes a price</h2>
              <ol className="mo-pc__steps">
                <li className="mo-pc__step">
                  <h3>The bond&rsquo;s schedule, counted from maturity</h3>
                  <p>Each coupon date is counted back from maturity, then moved to a business day. Accrual runs on the unadjusted dates.</p>
                  <figure className="mo-pc__visual">
                    <div className="mw" role="img" aria-label="The coupon schedule of a 5% bond maturing 15 June 2030: accrual dates and payment dates">
                      <div className="mw__bar"><span className="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span><span>Schedule · 5% 2030, semi-annual</span></div>
                      <div className="mw__row mw__row--head"><span>Accrual from</span><span>Accrual to</span><span>Pays</span><span>Coupon</span></div>
                      <div className="mw__row is-key"><span>2024-12-15</span><span>2025-06-15</span><span>2025-06-16</span><span>2.50</span></div>
                      <div className="mw__row"><span>2025-06-15</span><span>2025-12-15</span><span>2025-12-15</span><span>2.50</span></div>
                      <div className="mw__row"><span>2025-12-15</span><span>2026-06-15</span><span>2026-06-15</span><span>2.50</span></div>
                      <div className="mw__row"><span>2029-06-15</span><span>2029-12-15</span><span>2029-12-17</span><span>2.50</span></div>
                      <div className="mw__row"><span>2029-12-15</span><span>2030-06-15</span><span>2030-06-17</span><span>102.50</span></div>
                    </div>
                  </figure>
                </li>
                <li className="mo-pc__step">
                  <h3>The engine&rsquo;s yield solver, checked in decimals</h3>
                  <p>A fast float search proposes the yield. It is kept only if it re-prices in 34-digit decimals to within 1e-8.</p>
                  <figure className="mo-pc__visual">
                    <div className="mw" role="img" aria-label="The yield solved from a clean price of 97.125 in four Newton steps, re-priced exactly">
                      <div className="mw__bar"><span className="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span><span>Solve · clean price 97.125</span></div>
                      <div className="mw__row"><span>Quote</span><span>Clean price</span><span></span><span>97.125</span></div>
                      <div className="mw__row"><span>Newton steps</span><span></span><span></span><span>4</span></div>
                      <div className="mw__row"><span>Solved yield</span><span></span><span></span><span>5.6925254577%</span></div>
                      <div className="mw__row is-key"><span>Re-priced clean</span><span>34 digits</span><span></span><span>97.1250000000</span></div>
                    </div>
                  </figure>
                </li>
                <li className="mo-pc__step">
                  <h3>Risk figures and demand for each bond</h3>
                  <p>Durations, convexity and DV01 come from the same discounting pass, with the demand change for one basis point.</p>
                  <figure className="mo-pc__visual">
                    <div className="mw" role="img" aria-label="Risk figures for the 5% 2030 bond at a 6.13% yield">
                      <div className="mw__bar"><span className="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span><span>Risk · yield 6.13%</span></div>
                      <div className="mw__row"><span>Macaulay duration</span><span></span><span></span><span>4.2567549001</span></div>
                      <div className="mw__row"><span>Modified duration</span><span></span><span></span><span>4.1301653326</span></div>
                      <div className="mw__row"><span>Convexity</span><span></span><span></span><span>20.4138575415</span></div>
                      <div className="mw__row is-key"><span>DV01, 1m face</span><span></span><span></span><span>398.2687863389</span></div>
                      <div className="mw__row"><span>Demand per bp</span><span></span><span></span><span>0.0619524800%</span></div>
                    </div>
                  </figure>
                </li>
              </ol>
            </div>
            <div className="mo-pc__visuals frame"></div>
          </div>
        </section>

        {/* FAQ: every answer open. */}
        <section className="section" id="questions" aria-labelledby="questions-h">
          <div className="wrap">
            <div className="grid grid--top">
              <div className="span-5 stack-4">
                <h2 id="questions-h">Questions</h2>
                <p className="muted">What desks ask before they trust a new pricer.</p>
              </div>
              <div className="faq span-6 start-7">
                <div className="faq__item"><h3>Which bonds can it price?</h3><p>Fixed-rate bonds paying 1, 2, 4 or 12 coupons a year, zero coupons too, on ACT/ACT ISMA, ACT/360, ACT/365F or 30/360.</p></div>
                <div className="faq__item"><h3>Why does the engine use decimals?</h3><p>A float stores 0.1 as 0.1000000000000000055. The engine keeps 34 digits, so one input gives the same digits on every machine.</p></div>
                <div className="faq__item"><h3>What happens to a bad bond row?</h3><p>It becomes an error row with a class and a code, such as INVALID_MATURITY. Every other row still prices.</p></div>
                <div className="faq__item"><h3>What does the engine not do?</h3><p>It prices off one yield per bond. There is no zero curve, no floating coupon and no call schedule yet.</p></div>
              </div>
            </div>
          </div>
        </section>
        {/* SPLIT-TEXT-LEFT on the surface band: what is checked, beside the suite running. */}
        <section className="section ground-surface" id="checks" aria-labelledby="checks-h">
          <div className="wrap">
            <div className="grid">
              <div className="span-5 stack-6">
                <h2 id="checks-h">Checked against QuantLib and Excel</h2>
                <p className="t-lead">Every change runs 286 tests: seven bonds worked by hand, Excel&rsquo;s PRICE example, and random bonds priced and solved back.</p>
                <p>QuantLib 1.44 agrees on price to 1.1e-11 and on yield to 5e-13.</p>
                <p>A file of 55 hostile rows: 50 rejected, each with its reason code.</p>
                <p>24,803 rows a second on an eight-core Apple M1, byte for byte the file one process writes.</p>
                <p><a className="link" href="#questions">Read the questions</a></p>
              </div>
              <div className="frame frame--split span-6 start-7">
                <div className="stage">
                  <div className="at-rise fit" style={css({ "--fit-max": "520px", "--ax": "max(24px, 50% - 260px)", "--ay": "40px", "--ay-sm": "24px" })} data-ui-loop>
                    <div className="ui ui-panel ui-term" data-ui="terminal-run">
                      <div className="ui-term__head">
                        <span className="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span>
                        <span className="ui-term__title">yubi/bondengine</span>
                        <span className="ui-meta">zsh</span>
                        <span className="ui-spacer"></span>
                      </div>
                      <div className="ui-term__screen" data-term-screen>
                        <div className="ui-term__track" data-term-track>
                          <div className="ui-term__ln ui-term__cmd"><span className="ui-term__cwd">~/<span className="ui-term__up">yubi/</span>bondengine</span><span className="ui-term__sig">$</span><span className="ui-term__typed" data-term-cmd>make test</span></div>
                          <div className="ui-term__ln ui-term__meter" data-term-out data-term-meter><span className="ui-term__bar" style={css({ "--p": 1 })}><i></i></span><span className="ui-term__count" data-term-count>17 of 17 files</span></div>
                          {TEST_FILES.map(([file, n]) => (
                            <div key={file} className="ui-term__ln ui-term__log" data-term-out data-term-step><Tick /><span className="ui-term__path">{file}</span><span className="ui-term__n">{n} tests</span></div>
                          ))}
                          <div className="ui-term__ln ui-term__gap" data-term-out aria-hidden="true"></div>
                          <div className="ui-term__ln ui-term__sum" data-term-out><span className="ui-term__key">Test files</span><span className="ui-term__val">18 passed</span><span className="ui-term__dim">(18)</span></div>
                          <div className="ui-term__ln ui-term__sum" data-term-out><span className="ui-term__key">Tests</span><span className="ui-term__val">286 passed</span><span className="ui-term__dim">(286)</span></div>
                          <div className="ui-term__ln ui-term__done" data-term-out data-term-done><span className="ui-term__ok"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="m4.5 8.3 2.4 2.4 4.6-5" /></svg></span><b>Done</b><span className="ui-term__dim">in 10.27s</span></div>
                          <div className="ui-term__ln ui-term__cmd" data-term-next><span className="ui-term__cwd">~/<span className="ui-term__up">yubi/</span>bondengine</span><span className="ui-term__sig">$</span><span className="ui-term__typed"></span><i className="ui-term__caret" aria-hidden="true"></i></div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

      </main>

      <footer className="footer closing footer--statement" id="contact" aria-labelledby="close-h">
        <div className="wrap">
          <div className="closing__cta close--word">
            <div className="section-head--split">
              <div>
                <h2 id="close-h">Price a bond on the test page</h2>
                <p className="t-lead">Any term sheet, a yield or a clean price, and the exact digits back.</p>
              </div>
              <a className="btn btn--primary" href="/test">Price a bond<Arrow /></a>
            </div>
            <p className="close__word" aria-hidden="true">bondengine</p>
          </div>
          <div className="closing__links">
            <div className="grid">
              <div className="span-4 stack-4">
                <a className="nav__logo" href="#top">bondengine</a>
                <p className="footer__lede">Exact prices for fixed-rate bonds.</p>
              </div>
              <div className="span-2 footer__col"><h3>Engine</h3><ul><li><a href="#engine">Live pricer</a></li><li><a href="/batch">Price a file</a></li></ul></div>
              <div className="span-2 footer__col"><h3>Method</h3><ul><li><a href="#method">Solver</a></li><li><a href="#method">Risk figures</a></li></ul></div>
              <div className="span-2 footer__col"><h3>Checks</h3><ul><li><a href="#checks">Test suite</a></li><li><a href="#checks">QuantLib</a></li></ul></div>
              <div className="span-2 footer__col"><h3>Docs</h3><ul><li><a href="/docs#bonds-csv">File formats</a></li><li><a href="/docs#cli">Command line</a></li></ul></div>
            </div>
            <div className="footer__legal">
              <span>&copy; 2026 bondengine</span>
              <div className="socials"></div>
            </div>
          </div>
        </div>
      </footer>
    </>
  );
}
