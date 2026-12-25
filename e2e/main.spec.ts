import { expect, test, type Page } from "@playwright/test";

const openPage = (page: Page, name: string) =>
  page.getByRole("navigation", { name: "Pages" }).getByRole("link", { name }).click();

async function useTestModel(page: Page, scenario: "normal" | "slow" | "error") {
  await openPage(page, "Settings");
  await page.getByRole("radio", { name: /^Test model/ }).click();
  await page.getByLabel("Model name").fill(scenario);
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Saved.")).toBeVisible();
}

async function send(page: Page, text: string) {
  await page.getByLabel("Write a message").fill(text);
  await page.keyboard.press("Enter");
}

test("the main path, from choosing a model to switching Chat off and on", async ({ page }) => {
  const title = `سلام Jimi ${String(Date.now())}`;
  const log = page.getByRole("log");
  const details = log.getByRole("group");

  await page.goto("/");
  await expect(page.getByText("Everything is running.")).toBeVisible();

  await test.step("the connection is set and tested", async () => {
    await useTestModel(page, "normal");
    await page.getByRole("button", { name: "Test connection" }).click();
    await expect(page.getByText("The model answered.")).toBeVisible();
    await useTestModel(page, "slow");
  });

  await test.step("a reply streams, and Stop keeps what has arrived", async () => {
    await openPage(page, "Chat");
    await send(page, title);
    await expect(log).toContainText("This is the test model");
    await expect(log.getByText("Answering…")).toBeVisible(); // text is there before the end
    await page.getByRole("button", { name: "Stop" }).click();
    await expect(log.getByText("Stopped.", { exact: true })).toBeVisible();
    await expect(log).toContainText("This is the test model");
    await details.locator("summary").click();
    await expect(details.getByText("Stopped", { exact: true })).toBeVisible();
  });

  await test.step("a finished and a failed reply show their run", async () => {
    await useTestModel(page, "normal");
    await openPage(page, "Chat");
    await send(page, "second");
    await expect(details).toHaveCount(2);
    await expect(details.last().locator("summary")).toContainText(/\d\.\d s/);

    await useTestModel(page, "error");
    await openPage(page, "Chat");
    await send(page, "third");
    await expect(log.getByRole("alert")).toContainText("The connection to the provider was lost.");
    await expect(details).toHaveCount(3);
  });

  await test.step("after a reload the tabs are back, and Home finds the conversation", async () => {
    await page.reload();
    await expect(page.getByRole("tab", { name: "Chat" })).toHaveAttribute("aria-selected", "true");
    await openPage(page, "Home");
    const runs = page.getByRole("table", { name: "Recent runs" });
    for (const status of ["Stopped", "Completed", "Failed"]) {
      await expect(runs.getByRole("cell", { name: status }).first()).toBeVisible();
    }
    await page.getByRole("tabpanel").getByRole("button", { name: title }).click();
    await expect(details).toHaveCount(3);
    await expect(log).toContainText("second");
  });

  await test.step("switching Chat off removes it, and the rest stays healthy", async () => {
    const link = page.getByRole("link", { name: "Chat" });
    const api = async (path: string) => (await page.request.get(path)).status();
    await openPage(page, "Modules");
    await page.getByRole("switch", { name: "Use Chat" }).click();
    await expect(link).toHaveCount(0);
    expect(await api("/api/modules/chat/conversations")).toBe(404);
    expect(await api("/api/health")).toBe(200);

    await page.getByRole("switch", { name: "Use Chat" }).click();
    await expect(link).toHaveCount(1);
    expect(await api("/api/modules/chat/conversations")).toBe(200);
  });

  await test.step("a deleted conversation is gone", async () => {
    await openPage(page, "Chat");
    const item = page.getByRole("navigation", { name: "Conversations" }).getByText(title);
    await item.click();
    await page.getByRole("button", { name: "Delete" }).click();
    await page.getByRole("alertdialog").getByRole("button", { name: "Delete" }).click();
    await expect(item).toHaveCount(0);
  });
});
