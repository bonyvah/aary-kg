// An exam from paper to results: a teacher writes the sheet and starts it for a group, a student
// takes it, the teacher sees the attempt and its score.
import { BASE, api, createGroup, createUser, page, signIn, text, unique, waitText } from "./helpers.mjs";

export default async function run(browser, t) {
  const tag = unique();
  const group = await createGroup(browser, t, `Экзамен ${tag}`);
  const teacher = await createUser(browser, t, `examiner.${tag}`, `Экзаменатор ${tag}`);
  const student = await createUser(browser, t, `pupil.${tag}`, `Ученик ${tag}`, { role: "student", groupId: group.id });

  // --- the teacher writes the sheet ---
  const host = await page(browser, t, "teacher");
  await signIn(host, teacher.login, teacher.password);
  await host.goto(`${BASE}/exams/manage/new`);
  await host.getByRole("button", { name: "Сохранить" }).click();
  await waitText(host, "Заполните пустые поля");
  // the empty question sent the editor to the questions view: fill it, then the title in the settings
  await host.getByLabel("Вопрос", { exact: true }).fill("Столица Кыргызстана?");
  const shapes = ["Красный треугольник", "Синий ромб", "Жёлтый круг", "Зелёный квадрат"];
  for (const [i, answer] of ["Ош", "Бишкек", "Нарын", "Каракол"].entries()) await host.getByLabel(`Ответ: ${shapes[i]}`).fill(answer);
  await host.getByRole("radio", { name: /Синий ромб/ }).click();
  await host.getByRole("button", { name: "Назад к настройкам" }).click();
  const title = `География ${tag}`;
  await host.getByLabel("Название экзаменационного листа").fill(title);
  await host.getByRole("button", { name: "Сохранить" }).click();
  await host.waitForURL(/\/dashboard/);
  const sheets = await api(host, "GET", "/exams");
  const sheet = sheets.body.find((e) => e.title === title);
  t.ok("the exam sheet is saved", Boolean(sheet), JSON.stringify(sheets.body).slice(0, 200));

  // --- and starts it for the group ---
  await host.goto(`${BASE}/exam-sessions/new?exam=${sheet.id}`);
  await host.getByLabel("Группа", { exact: true }).selectOption({ label: group.name });
  await waitText(host, "1 ученик");
  await host.getByRole("button", { name: "Начать экзамен" }).click();
  await host.waitForURL(/\/exam-sessions\/[0-9a-f-]{36}$/);
  await waitText(host, student.name);
  t.ok("the session lists the group's student, not started", (await text(host)).includes("Не начал"));

  // --- the student takes it ---
  const pupil = await page(browser, t, "student");
  await signIn(pupil, student.login, student.password, "student");
  await pupil.getByRole("link", { name: title }).click();
  await pupil.getByRole("button", { name: "Начать", exact: true }).click();
  await waitText(pupil, "Столица Кыргызстана?");
  // headless browsers may refuse full screen: the cover asks again, the answer goes on regardless
  const gate = pupil.getByRole("alertdialog");
  if (await gate.isVisible().catch(() => false)) await gate.getByRole("button", { name: "Во весь экран" }).click();
  await pupil.getByRole("button", { name: "Бишкек" }).click();
  await pupil.getByRole("button", { name: "Вопрос 1, есть ответ" }).waitFor({ timeout: 8000 });
  await pupil.getByRole("button", { name: "Сдать" }).last().click();
  await pupil.locator("dialog[open]").getByRole("button", { name: "Сдать" }).click();
  await waitText(pupil, "Сдан");
  t.ok("the student submits the exam", true);

  // --- the teacher sees the attempt and its score ---
  await host.reload();
  await waitText(host, "Сдал");
  const results = await text(host);
  t.ok("the teacher sees the attempt as submitted", results.includes("Сдал"));
  t.ok("with its score", results.includes("1 / 1"), results.includes("1 / 1") ? "" : results.slice(0, 400));
}
