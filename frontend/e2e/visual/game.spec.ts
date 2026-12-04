// The game screens players and hosts see most, in both languages: a real game on the seeded stack.
// Points are flat (no speed), motion is reduced (scores are final at once) and the timer and the
// PIN are masked, and Math.random is seeded (avatars, the waiting screen's sayings), so the shots
// do not depend on timing or chance.
// Needs E2E_TEACHER_LOGIN / E2E_TEACHER_PASSWORD (make visual passes the seeded teacher).
import { readFileSync } from "node:fs";
import { expect, test, type Browser, type Page } from "@playwright/test";
import { hostProceed } from "../helpers.mjs";

const PHONE = { width: 390, height: 844 };
const PROJECTOR = { width: 1920, height: 1080 };
const LOCALES = ["ru", "ky"] as const;
type Locale = (typeof LOCALES)[number];

const TEACHER = process.env.E2E_TEACHER_LOGIN;
const PASSWORD = process.env.E2E_TEACHER_PASSWORD;

// Labels by message key, in the locale under test.
type Messages = { [key: string]: string | Messages };
const flatten = (m: Messages, prefix = ""): [string, string][] =>
  Object.entries(m).flatMap(([k, v]) => (typeof v === "string" ? [[`${prefix}${k}`, v]] : flatten(v, `${prefix}${k}.`)));
const MESSAGES = Object.fromEntries(
  LOCALES.map((locale) => [locale, new Map(flatten(JSON.parse(readFileSync(`messages/${locale}.json`, "utf8")) as Messages))]),
) as Record<Locale, Map<string, string>>;
function label(locale: Locale, key: string): string {
  const value = MESSAGES[locale].get(key);
  if (!value) throw new Error(`no ${locale} string for ${key}`);
  return value;
}

const SHAPES = ["red", "blue", "yellow", "green"].map((color) => `common.answerShape.${color}`);
const QUIZ = {
  title: "Столицы",
  questions: [
    { id: "q1", text: "Столица Кыргызстана?", answers: ["Ош", "Бишкек", "Нарын", "Каракол"], correct: 2, seconds: 60 },
    { id: "q2", text: "Столица Казахстана?", answers: ["Астана", "Алматы", "Шымкент", "Тараз"], correct: 1, seconds: 60 },
  ],
};

async function open(browser: Browser, baseURL: string, locale: Locale, viewport: { width: number; height: number }, seed = 1) {
  const context = await browser.newContext({ viewport, locale: locale === "ky" ? "ky-KG" : "ru-RU", reducedMotion: "reduce" });
  // mulberry32: the same "random" numbers on every run, different per seed
  await context.addInitScript((start: number) => {
    let a = start;
    Math.random = () => {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }, seed);
  await context.addCookies([{ name: "NEXT_LOCALE", value: locale, url: baseURL }]);
  return context.newPage();
}

// The timer, and the PIN in the host's top bar (a new one every game).
const changing = (p: Page) => [p.getByRole("progressbar"), p.locator("header").getByText(/^\d{3} \d{3}$/)];
async function shot(p: Page, name: string) {
  await p.evaluate(() => document.fonts.ready);
  await expect(p).toHaveScreenshot(name, { mask: changing(p), timeout: 15_000 });
}

for (const locale of LOCALES) {
  test(`game screens, ${locale}`, async ({ browser, baseURL }) => {
    test.skip(!TEACHER || !PASSWORD, "set E2E_TEACHER_LOGIN and E2E_TEACHER_PASSWORD");
    test.setTimeout(180_000);
    const base = baseURL ?? "";
    const L = (key: string) => label(locale, key);
    const proceed = () => hostProceed(host, { next: L("host.live.continue"), mercy: L("host.cheaters.actions.mercy") });

    // --- the host: a quiz of two questions, flat points ---
    const host = await open(browser, base, locale, PROJECTOR);
    const login = await host.request.post(`${base}/api/auth/login`, { data: { login: TEACHER, password: PASSWORD } });
    expect(login.status()).toBe(200);
    const quiz = await (await host.request.post(`${base}/api/quizzes`, { data: QUIZ })).json();
    await host.goto(`/host/${quiz.id}`);
    await host.getByText(L("host.lobby.waiting")).first().waitFor();
    await host.getByText(L("host.lobby.flatScoring")).click();
    const pin = (await host.locator("p.text-display-xl").innerText()).replace(/\s/g, "");

    // --- two players: Айдана answers right, Бекболот wrong ---
    async function join(nickname: string, seed: number) {
      const p = await open(browser, base, locale, PHONE, seed);
      await p.goto(`/?pin=${pin}`);
      await p.waitForFunction((value) => document.querySelector("input")?.value === value, pin);
      await p.getByRole("button", { name: L("player.join.submit") }).click();
      await p.getByLabel(L("player.nickname.label")).fill(nickname);
      await p.getByRole("button", { name: L("player.join.submit") }).click();
      await p.getByText(L("player.lobby.hint")).first().waitFor();
      // the server gives a random character: «shuffle» picks one with the seeded random, the same every run
      await p.getByRole("button", { name: L("player.character.change") }).click();
      await p.getByRole("button", { name: L("player.character.shuffle") }).click();
      await p.getByRole("button", { name: L("player.character.done") }).click();
      await p.getByText(L("player.lobby.hint")).first().waitFor();
      return p;
    }
    const aidana = await join("Айдана", 7);
    const bek = await join("Бекболот", 11);
    async function tap(p: Page, shape: number) {
      const gate = p.getByRole("alertdialog");
      if (await gate.isVisible()) {
        await gate.getByRole("button").click();
        await gate.waitFor({ state: "detached" });
      }
      await p.getByRole("button", { name: L(SHAPES[shape - 1]) }).click();
    }

    // --- question 1 ---
    await host.getByRole("button", { name: L("host.lobby.start") }).click();
    await host.getByText("Бишкек").waitFor();
    await aidana.getByRole("button", { name: L(SHAPES[1]) }).waitFor();
    const gate = aidana.getByRole("alertdialog");
    if (await gate.isVisible()) {
      await gate.getByRole("button").click();
      await gate.waitFor({ state: "detached" });
    }
    await shot(aidana, `game-player-question-${locale}.png`);
    await shot(host, `game-host-question-${locale}.png`);
    await tap(aidana, 2);
    await shot(aidana, `game-player-answered-${locale}.png`);
    await tap(bek, 4);
    await aidana.getByText(L("player.result.correct")).first().waitFor();
    await shot(aidana, `game-player-result-${locale}.png`);
    await proceed();
    await host.getByText("Бекболот").first().waitFor();
    await shot(host, `game-host-leaderboard-${locale}.png`);

    // --- question 2, then the podium ---
    for (let step = 0; step < 3 && !(await host.getByText("Столица Казахстана?").isVisible()); step += 1) await proceed();
    await tap(aidana, 1);
    await tap(bek, 3);
    await aidana.getByText(L("player.result.correct")).first().waitFor();
    const winner = L("player.podium.crown");
    for (let step = 0; step < 3 && !(await host.getByText(winner).first().isVisible()); step += 1) await proceed();
    await aidana.getByText(winner).first().waitFor();
    await shot(host, `game-host-podium-${locale}.png`);
    await shot(aidana, `game-player-podium-${locale}.png`);
  });
}
