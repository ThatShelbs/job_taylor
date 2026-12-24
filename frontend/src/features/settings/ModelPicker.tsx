import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";

const CUSTOM = "custom";

/** A model name the Claude tool keeps pointed at its newest version, or one exact model id. */
export function ModelPicker({
  value,
  onChange,
  models = ["sonnet", "opus", "haiku"],
}: {
  value: string;
  onChange: (model: string) => void;
  models?: string[];
}) {
  const [picked, setPicked] = useState(false);
  const custom = picked || !models.includes(value);
  return (
    <>
      <div className="flex flex-wrap gap-2">
        <Select
          aria-label="Model"
          value={custom ? CUSTOM : value}
          onValueChange={(v) => {
            setPicked(v === CUSTOM);
            onChange(v === CUSTOM ? "" : v);
          }}
          className="w-48"
          options={[
            ...models.map((m) => ({ value: m, label: <span className="capitalize">{m}</span> })),
            { value: CUSTOM, label: "Custom model id" },
          ]}
        />
        {custom && (
          <Input
            value={value}
            onChange={(e) => onChange(e.target.value.replace(/\s/g, ""))}
            placeholder="claude-opus-5-6"
            spellCheck={false}
            className="w-56"
            aria-label="Custom model id"
          />
        )}
      </div>
      {custom && (
        <p className="mt-2 text-xs text-muted-foreground">
          Stays on exactly this model. Pick a name from the list to move to new versions as they come out.
        </p>
      )}
    </>
  );
}
