import { render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi as vitest } from "vitest";
import btc from "../../../tests/fixtures/site/btc.json";
import goldOk from "./fixtures/gold_ok.json";
import usOkLow from "./fixtures/us_equities_ok_low.json";
import goldNoSkill from "./fixtures/gold_no_skill.json";
import overviewMixed from "./fixtures/overview_mixed.json";
import { fmtPct } from "../lib/format";
import { OverviewPage } from "../pages/OverviewPage";
import { MarketPage } from "../pages/MarketPage";
import { MethodologyPage } from "../pages/MethodologyPage";

const state: { files: Record<string, unknown> } = { files: {} };
const reset = () => {
  state.files = { overview: overviewMixed, gold: goldOk, btc, us_equities: usOkLow };
};
beforeEach(reset);
vitest.mock("../lib/loader", () => ({
  loadFile: (name: string) => Promise.resolve(state.files[name]),
  loadManifest: () => Promise.resolve(null),
}));

describe("pages render against fixtures", () => {
  it("overview shows composites, market cards and disclaimer", async () => {
    render(
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Điều kiện tài chính")).toBeInTheDocument();
    expect(screen.getByText("Kinh tế toàn cầu")).toBeInTheDocument();
    expect(screen.getAllByText(/Độ tin cậy/).length).toBeGreaterThan(0);
    expect(screen.getByText("Không phải lời khuyên đầu tư")).toBeInTheDocument();
    expect(screen.getByLabelText("Mức 2 trên 5: Trung tính")).toBeInTheDocument();
    expect(screen.getByLabelText("Mức 4 trên 5: Thận trọng")).toBeInTheDocument();
  });

  it("market page shows both horizons, confidence, n_eff and baseline skill", async () => {
    render(
      <MemoryRouter initialEntries={["/gold"]}>
        <Routes>
          <Route path=":id" element={<MarketPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Vàng" })).toBeInTheDocument();
    expect(screen.getByLabelText("Ngắn hạn")).toBeInTheDocument();
    expect(screen.getByLabelText("Trung hạn")).toBeInTheDocument();
    expect(screen.getAllByText(/n_eff/).length).toBe(2);
    expect(screen.getAllByText("Chưa vượt đường cơ sở").length).toBeGreaterThan(0);
  });

  it("btc page: both horizons no_skill, band-only, medium caveat, no secondary P(up)", async () => {
    render(
      <MemoryRouter initialEntries={["/btc"]}>
        <Routes>
          <Route path=":id" element={<MarketPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Bitcoin" })).toBeInTheDocument();
    expect(screen.getAllByText(/Độ tin cậy: Thấp/).length).toBe(2);
    expect(screen.getAllByTestId("no-skill").length).toBe(2);
    expect(screen.queryByTestId("p-up-secondary")).toBeNull();
    expect(screen.getAllByText("Dải khí hậu (lịch sử)").length).toBe(2);
    // Bands are already simple returns (no second conversion in the page).
    for (const h of btc.horizons) {
      const b = h.return_band;
      const re = new RegExp(`p10 ${fmtPct(b.p10, true)} · p50 ${fmtPct(b.p50, true).replace("+", "\\+")}`);
      expect(screen.getByText(re)).toBeInTheDocument();
    }
    const caveat = /Lưu ý: dải này là phân phối lịch sử không điều kiện/;
    expect(within(screen.getByLabelText("Trung hạn")).getByText(caveat)).toBeInTheDocument();
    expect(within(screen.getByLabelText("Ngắn hạn")).queryByText(caveat)).toBeNull();
    expect(screen.getByText("Lưu ý rủi ro tiền mã hóa")).toBeInTheDocument();
    expect(screen.getAllByText(/Coin Metrics/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Dữ liệu nội bộ/).length).toBeGreaterThan(0);
    expect(screen.getByText("Không phải lời khuyên đầu tư")).toBeInTheDocument();
  });

  it("us_equities ok-Low: short shows P(up) 55% with Low badge", async () => {
    render(
      <MemoryRouter initialEntries={["/us_equities"]}>
        <Routes>
          <Route path=":id" element={<MarketPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Chứng khoán Mỹ" })).toBeInTheDocument();
    expect(screen.getAllByText(/Độ tin cậy: Thấp/).length).toBe(1);
    expect(screen.getAllByLabelText(/P\(tăng\)/).length).toBeGreaterThan(0);
    expect(screen.queryByTestId("no-skill")).toBeNull();
  });

  it("overview: no_skill card shows badge instead of P(up); ok card keeps bar", async () => {
    render(
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>,
    );
    expect(await screen.findByTestId("no-skill-global_macro-short")).toHaveTextContent("Mô hình chưa có kỹ năng");
    expect(screen.getAllByLabelText(/Trung hạn P\(tăng\): 60.0%/).length).toBeGreaterThan(0);
    expect(screen.queryByLabelText(/Ngắn hạn P\(tăng\): NaN/)).toBeNull();
  });

  it("market page no_skill: base rate, climatology band label, no ProbBar", async () => {
    state.files.gold = goldNoSkill;
    render(
      <MemoryRouter initialEntries={["/gold"]}>
        <Routes>
          <Route path=":id" element={<MarketPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Vàng" })).toBeInTheDocument();
    expect(screen.getByTestId("no-skill")).toHaveTextContent("Mô hình chưa có kỹ năng");
    expect(screen.getByTestId("base-rate")).toHaveTextContent("Tần suất lịch sử tăng 58.0%");
    expect(screen.getByText("Dải khí hậu (lịch sử)")).toBeInTheDocument();
    expect(screen.getAllByText("Dải theo mô hình").length).toBe(1);
    expect(screen.getAllByLabelText(/P\(tăng\)/).length).toBe(1);
    expect(screen.getAllByText(/n_eff/).length).toBe(2);
    expect(screen.getByText("Không phải lời khuyên đầu tư")).toBeInTheDocument();
  });

  it("methodology page renders", () => {
    render(<MethodologyPage />);
    expect(screen.getByRole("heading", { name: "Phương pháp" })).toBeInTheDocument();
  });
});
