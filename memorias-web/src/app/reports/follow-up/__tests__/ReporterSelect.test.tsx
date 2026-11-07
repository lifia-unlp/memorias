import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import ReporterSelect from "../ReporterSelect";
import { getFollowUpReporters } from "../actions";
vi.mock("../actions", () => ({ getFollowUpReporters: vi.fn() }));
describe("ReporterSelect", () => {
  it("defaults to the current account and supports selecting another active account", async () => {
    vi.mocked(getFollowUpReporters).mockResolvedValue({ currentUserId: "u1", users: [
      { id: "u1", name: "Alice", email: "a@example.com" },
      { id: "u2", name: null, email: "b@example.com" },
    ] });
    const onChange = vi.fn();
    render(<ReporterSelect onChange={onChange} />);
    await screen.findByRole("option", { name: "b@example.com" });
    expect(screen.getByLabelText("On behalf of")).toHaveValue("");
    expect(screen.getByRole("option", { selected: true })).toHaveTextContent("Alice");
    fireEvent.change(screen.getByLabelText("On behalf of"), { target: { value: "u2" } });
    expect(onChange).toHaveBeenCalledWith("u2");
  });
  it("preserves inactive historical attribution and reports a failed load", async () => {
    vi.mocked(getFollowUpReporters).mockRejectedValue(new Error("Unavailable"));
    const onChange = vi.fn();
    render(<ReporterSelect existingLabel="Former colleague" onChange={onChange} />);
    expect(screen.getByRole("option", { selected: true })).toHaveTextContent("Former colleague");
    expect(await screen.findByText(/Could not load users/)).toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });
});
