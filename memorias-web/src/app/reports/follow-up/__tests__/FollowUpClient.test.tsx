import { render, screen, fireEvent, within, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import FollowUpClient from "../FollowUpClient";
import { createFollowUpItem, updateFollowUpHistory, updateFollowUpItemStatus } from "../actions";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("../actions", () => ({
  getFollowUpReporters: vi.fn().mockResolvedValue({ currentUserId: "u1", users: [
    { id: "u1", name: "Alice", email: "alice@example.com" },
    { id: "u2", name: "Bob", email: "bob@example.com" },
  ] }),
  createFollowUpItem: vi.fn().mockResolvedValue({ success: true }),
  updateFollowUpItemStatus: vi.fn().mockResolvedValue({ success: true }),
  updateFollowUpHistory: vi.fn().mockResolvedValue({ success: true }),
  deleteFollowUpHistory: vi.fn(), archiveFollowUpItem: vi.fn(), updateFollowUpItem: vi.fn(), deleteFollowUpItem: vi.fn(),
}));
const item = {
  id: "i1", title: "Test project", category: "PROJECT" as const, status: "PLANNING" as const,
  description: "Goal", archived: false, owners: [], updatedAt: new Date().toISOString(),
  history: [{ id: "h1", fromStatus: "PLANNING", toStatus: "PLANNING", notes: "Original note", meetingDate: new Date().toISOString(), loggedBy: { name: "Alice", email: "alice@example.com" } }],
};
const props = { initialItems: [item], members: [], currentMember: null, publications: [], projects: [], theses: [], scholarships: [] };
async function chooseBob() {
  await screen.findByRole("option", { name: "Bob" });
  fireEvent.change(screen.getByLabelText("On behalf of"), { target: { value: "u2" } });
}
describe("Follow-up delegation", () => {
  beforeEach(() => vi.clearAllMocks());
  it("creates the initial update without a reporter selector", async () => {
    render(<FollowUpClient {...props} />);
    fireEvent.click(screen.getByRole("button", { name: "Create Item" }));
    fireEvent.change(screen.getByLabelText("Title / Idea"), { target: { value: "New plan" } });
    expect(screen.queryByLabelText("On behalf of")).not.toBeInTheDocument();
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Create Item" }));
    await waitFor(() => expect(createFollowUpItem).toHaveBeenCalledWith(expect.objectContaining({ title: "New plan" })));
  });
  it("saves progress without a reporter selector", async () => {
    render(<FollowUpClient {...props} />);
    fireEvent.click(screen.getByRole("button", { name: "Update" }));
    expect(screen.queryByLabelText("On behalf of")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Add progress notes or news"), { target: { value: "New note" } });
    fireEvent.click(screen.getByRole("button", { name: "Save Update" }));
    await waitFor(() => expect(updateFollowUpItemStatus).toHaveBeenCalledWith("i1", "PLANNING", "New note"));
  });
  it("shows On behalf of and changes the represented account in history", async () => {
    render(<FollowUpClient {...props} />);
    expect(screen.getByText(/On behalf of Alice on/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /View history/ }));
    fireEvent.click(screen.getByRole("button", { name: "Edit Note" }));
    await chooseBob();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(updateFollowUpHistory).toHaveBeenCalledWith("h1", "Original note", "u2"));
  });
});
