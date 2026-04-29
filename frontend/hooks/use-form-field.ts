import * as React from "react"
import { useFormContext, type ControllerProps, type Path, type FieldValues, type ControllerFieldProps } from "react-hook-form"

export type FormFieldProps<
  TFieldValues extends FieldValues = FieldValues,
  TName extends Path<TFieldValues> = Path<TFieldValues>
> = Omit<ControllerProps<TFieldValues, TName>, "render"> & {
  render: (props: {
    field: ControllerFieldProps<TFieldValues, TName>
    fieldState: { invalid: boolean; isTouched: boolean; isDirty: boolean; error?: { message?: string } }
    formState: Record<string, unknown>
  }) => React.ReactElement
}

export function useFormField<
  TFieldValues extends FieldValues = FieldValues,
  TName extends Path<TFieldValues> = Path<TFieldValues>
>(name: TName) {
  const formContext = useFormContext<TFieldValues>()
  if (!formContext) {
    throw new Error("useFormField must be used within a Form")
  }
  const { control } = formContext
  return { name, control }
}
