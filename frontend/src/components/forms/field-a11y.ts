/** aria attributes that tie a form control to its error message (see Field). */
export function fieldA11y(name: string, error: unknown) {
  return {
    "aria-invalid": error ? true : undefined,
    "aria-describedby": error ? `${name}-error` : undefined,
  } as const;
}
