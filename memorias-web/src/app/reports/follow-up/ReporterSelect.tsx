"use client";

import { useEffect, useState } from "react";
import { TextField } from "@mui/material";
import { getFollowUpReporters } from "./actions";

export default function ReporterSelect({ value, onChange, existingLabel }: {
  value?: string;
  onChange: (id: string | undefined) => void;
  existingLabel?: string;
}) {
  const [data, setData] = useState<Awaited<ReturnType<typeof getFollowUpReporters>> | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    getFollowUpReporters().then(result => { if (active) setData(result); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);
  const current = data?.users.find(user => user.id === data.currentUserId);
  return <TextField select fullWidth size="small" label="On behalf of"
    value={value ?? ""} onChange={event => onChange(event.target.value || undefined)}
    slotProps={{ select: { native: true }, inputLabel: { shrink: true } }} sx={{ my: 1, minWidth: 180 }}
    helperText={failed ? "Could not load users. Close and reopen to retry." : "Person who will present this update in the meeting."}>
    <option value="">{existingLabel || current?.name || current?.email || "Current user"}</option>
    {data?.users.map(user => <option key={user.id} value={user.id}>{user.name || user.email}</option>)}
  </TextField>;
}
