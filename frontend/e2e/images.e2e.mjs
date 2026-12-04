// A question image from the editor to the players: uploaded and stored as WebP in the S3 store of
// the stack, then shown on the player's question screen.
import { fileURLToPath } from "node:url";
import { BASE, PHONE, api, createUser, page, signIn, unique, waitText } from "./helpers.mjs";

const PICTURE = fileURLToPath(new URL("./fixtures/question.png", import.meta.url));
const SHAPES = ["Красный треугольник", "Синий ромб", "Жёлтый круг", "Зелёный квадрат"];

export default async function run(browser, t) {
  const tag = unique();
  const account = await createUser(browser, t, `pictures.${tag}`, `Художник ${tag}`);
  const host = await page(browser, t, "teacher");
  await signIn(host, account.login, account.password);

  // --- the teacher adds a picture to a question ---
  await host.goto(`${BASE}/quizzes/manage/new`);
  await host.getByRole("button", { name: "Сохранить" }).click();
  await waitText(host, "Заполните пустые поля");
  await host.getByLabel("Вопрос", { exact: true }).fill("Какого цвета левая половина?");
  for (const [i, answer] of ["Красного", "Синего", "Жёлтого", "Зелёного"].entries())
    await host.getByLabel(`Ответ: ${SHAPES[i]}`).fill(answer);
  await host.getByRole("radio", { name: /Красный треугольник/ }).click();
  await host.locator("input[type=file]").first().setInputFiles(PICTURE);
  // the cropper opens with its own buttons next to the picture
  const cancel = host.getByRole("button", { name: "Отмена" });
  await cancel.waitFor();
  const upload = host.waitForResponse((r) => r.url().endsWith("/api/images") && r.request().method() === "POST");
  await cancel.locator("xpath=..").getByRole("button", { name: "Сохранить" }).click();
  const uploaded = await upload;
  t.ok("the picture is uploaded", uploaded.status() === 201, String(uploaded.status()));
  await host.getByRole("button", { name: "Заменить" }).waitFor();
  await host.getByRole("button", { name: "Назад к настройкам" }).click();
  const title = `Цвета ${tag}`;
  await host.getByLabel("Название викторины").fill(title);
  await host.getByRole("button", { name: "Сохранить" }).click();
  await host.waitForURL(/\/dashboard/);
  const quizzes = await api(host, "GET", "/quizzes");
  const quiz = quizzes.body.find((q) => q.title === title);
  t.ok("the quiz is saved", Boolean(quiz));

  // --- a game: the player sees it on the question screen ---
  await host.goto(`${BASE}/host/${quiz.id}`);
  await waitText(host, "Ждём игроков");
  const pin = (await host.locator("p.text-display-xl").innerText()).replace(/\s/g, "");
  const player = await page(browser, t, "player", { viewport: PHONE });
  await player.goto(`${BASE}/?pin=${pin}`);
  await player.waitForFunction((value) => document.querySelector("input")?.value === value, pin, { timeout: 5000 });
  await player.getByRole("button", { name: "Войти" }).click();
  await player.getByLabel("Никнейм").fill(`Зритель ${tag}`);
  await player.getByRole("button", { name: "Войти" }).click();
  await waitText(player, "Ты в игре");
  await host.getByRole("button", { name: "Начать игру" }).click();

  const picture = player.locator("main img").first();
  await picture.waitFor({ timeout: 15_000 });
  const loaded = await picture.evaluate(
    (img) =>
      new Promise((done) => {
        if (img.complete) done(img.naturalWidth);
        else img.addEventListener("load", () => done(img.naturalWidth), { once: true });
        img.addEventListener("error", () => done(0), { once: true });
      }),
  );
  t.ok("the player's question screen shows the picture", loaded > 0, `naturalWidth ${loaded}`);
  const src = await picture.getAttribute("src");
  const stored = await player.request.get(src);
  t.ok("it is served from the S3 store as WebP", stored.headers()["content-type"] === "image/webp", `${src} ${stored.headers()["content-type"]}`);
}
