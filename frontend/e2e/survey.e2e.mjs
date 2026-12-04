// An anonymous survey: the admin writes a sheet and starts it for a group, two students answer,
// the results show how many chose what and never who.
import { BASE, adminPage, createGroup, createUser, page, signIn, text, unique, waitText } from "./helpers.mjs";

export default async function run(browser, t) {
  const tag = unique();
  const group = await createGroup(browser, t, `Опрос ${tag}`);
  const students = [];
  for (const [i, name] of [`Айбек ${tag}`, `Нурай ${tag}`].entries())
    students.push(await createUser(browser, t, `survey${i}.${tag}`, name, { role: "student", groupId: group.id }));

  // --- the admin writes the sheet and starts it ---
  const admin = await adminPage(browser, t);
  await admin.goto(`${BASE}/admin/surveys/sheets/new`);
  const title = `Столовая ${tag}`;
  await admin.getByLabel("Название опроса").fill(title);
  await admin.getByLabel("Вопрос", { exact: true }).fill("Нравится ли обед?");
  await admin.getByRole("textbox", { name: "Вариант 1" }).fill("Да");
  await admin.getByRole("textbox", { name: "Вариант 2" }).fill("Нет");
  await admin.getByRole("button", { name: "Сохранить" }).click();
  await admin.waitForURL(/\/admin\/surveys\/sheets\/[0-9a-f-]{36}$/);
  t.ok("the survey sheet is saved", true);
  await admin.getByRole("link", { name: "Запустить" }).click();
  await admin.waitForURL(/\/admin\/surveys\/new\?sheet=/);
  await admin.getByText(group.name).click();
  await admin.getByRole("button", { name: "Запустить" }).click();
  await admin.waitForURL(/\/admin\/surveys\/[0-9a-f-]{36}$/);
  await waitText(admin, "Ответили 0 из 2");
  t.ok("the survey starts for the group's two students", true);

  // --- both students answer: one «Да», one «Нет» ---
  for (const [i, student] of students.entries()) {
    const p = await page(browser, t, student.login);
    await signIn(p, student.login, student.password, "student");
    await p.getByRole("link", { name: title }).click();
    // the radio itself is visually hidden: its label takes the click
    await p.getByRole("radiogroup").getByText(i === 0 ? "Да" : "Нет", { exact: true }).click();
    await p.getByRole("button", { name: "Отправить" }).click();
    await p.locator("dialog[open]").getByRole("button", { name: "Отправить" }).click();
    await waitText(p, "Ответы сохранены");
    await p.context().close();
  }
  t.ok("two students answer", true);

  // --- the results count the answers and name nobody ---
  await admin.reload();
  await waitText(admin, "Ответили 2 из 2");
  const results = await text(admin);
  t.ok("the results count both answers", results.includes("Ответили 2 из 2"));
  t.ok("the results show the choices", results.includes("Да") && results.includes("Нет"));
  const named = students.filter((s) => results.includes(s.name)).map((s) => s.name);
  t.ok("no student is named next to the answers", named.length === 0, named.join(", "));
}
