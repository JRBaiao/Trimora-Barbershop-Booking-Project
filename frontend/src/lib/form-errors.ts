import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

import { ApiError } from "./api";

/**
 * Put the backend's field errors on the form. Returns the message to show
 * above the form, or null when every error went next to its field.
 */
export function showServerError<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: readonly Path<T>[],
): string | null {
  if (!(error instanceof ApiError)) return "Something went wrong. Please try again.";
  let placed = false;
  for (const [field, messages] of Object.entries(error.fields)) {
    if ((fields as readonly string[]).includes(field) && messages[0]) {
      setError(field as Path<T>, { type: "server", message: messages[0] }, { shouldFocus: !placed });
      placed = true;
    }
  }
  return placed ? null : error.message;
}
