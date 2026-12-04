// Another teacher's quiz hosted straight from its library link (no copy), then the finished game's
// results exported as PDF and Excel.
import { readFile } from "node:fs/promises";
import { BASE, PHONE, api, createUser, hostProceed, page, signIn, text, unique, waitText } from "./helpers.mjs";

export default async function run(browser, t) {
  const tag = unique();
  // --- the author's quiz ---
  const author = await createUser(browser, t, `author.${tag}`, `Автор ${tag}`);
  const writer = await page(browser, t, "author");
  await signIn(writer, author.login, author.password);
  const title = `Чужая викторина ${tag}`;
  const quiz = (
    await api(writer, "POST", "/quizzes", {
      title,
      questions: [{ id: "q1", text: "Сколько будет 2 + 2?", answers: ["3", "4", "5", "6"], correct: 2, seconds: 20 }],
    })
  ).body;
  await writer.context().close();

  // --- another teacher opens the link and hosts it as it is ---
  const guest = await createUser(browser, t, `guest.${tag}`, `Гость ${tag}`);
  const host = await page(browser, t, "guest");
  await signIn(host, guest.login, guest.password);
  const before = (await api(host, "GET", "/quizzes")).body.length;
  await host.goto(`${BASE}/quizzes/library/${quiz.id}`);
  await waitText(host, title);
  t.ok("the library link shows the quiz and its author", (await text(host)).includes(author.name));
  await host.getByRole("link", { name: "Начать игру" }).click();
  await host.waitForURL(`**/host/${quiz.id}`);
  await waitText(host, "Ждём игроков");
  t.ok("hosting from the link copies nothing", (await api(host, "GET", "/quizzes")).body.length === before);

  const pin = (await host.locator("p.text-display-xl").innerText()).replace(/\s/g, "");
  const player = await page(browser, t, "player", { viewport: PHONE });
  await player.goto(`${BASE}/?pin=${pin}`);
  await player.waitForFunction((value) => document.querySelector("input")?.value === value, pin, { timeout: 5000 });
  await player.getByRole("button", { name: "Войти" }).click();
  const nickname = `Игрок ${tag}`;
  await player.getByLabel("Никнейм").fill(nickname);
  await player.getByRole("button", { name: "Войти" }).click();
  await waitText(player, "Ты в игре");
  await host.getByRole("button", { name: "Начать игру" }).click();
  await waitText(player, "Сколько будет");
  const gate = player.getByRole("alertdialog");
  if (await gate.isVisible().catch(() => false)) await gate.getByRole("button").click();
  await player.getByRole("button", { name: "Синий ромб" }).click();
  await waitText(player, "Верно");
  for (let step = 0; step < 3 && !(await text(host)).includes("Победитель"); step += 1) await hostProceed(host);
  await waitText(host, "Победитель");
  t.ok("the game from the link is played to the podium", true);

  // --- the report's exports ---
  await host.getByRole("link", { name: "Открыть отчёт" }).click();
  await host.waitForURL(/\/reports\/[0-9a-f]{32}/);
  await waitText(host, nickname);
  async function download(label) {
    const [file] = await Promise.all([host.waitForEvent("download"), host.getByRole("button", { name: label, exact: true }).click()]);
    const bytes = await readFile(await file.path());
    return { name: file.suggestedFilename(), bytes };
  }
  const pdf = await download("PDF");
  t.ok("the PDF export is a PDF", pdf.name.endsWith(".pdf") && pdf.bytes.subarray(0, 5).toString() === "%PDF-", pdf.name);
  const xlsx = await download("Excel");
  // an .xlsx file is a zip archive
  t.ok("the Excel export is an .xlsx", xlsx.name.endsWith(".xlsx") && xlsx.bytes.subarray(0, 2).toString() === "PK", xlsx.name);
  t.ok("both files have content", pdf.bytes.length > 1000 && xlsx.bytes.length > 1000, `${pdf.bytes.length} / ${xlsx.bytes.length}`);
}
