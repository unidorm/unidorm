import { useRef, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import AuthLayout from "../../components/auth/AuthLayout";
import { Button, FormMessage, Input } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useAuth } from "../../context/AuthContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";

/** Same as ALLOWED_EMAIL_DOMAINS on the backend (default kbtu.kz). */
const UNIVERSITY_DOMAIN = "kbtu.kz";

type Field = "firstName" | "lastName" | "email" | "password" | "confirm";

/** Letters (Latin, Cyrillic, Kazakh), with a hyphen or apostrophe inside, e.g. "Anna-Maria". */
const NAME = /^[\p{L}]+(?:[-' ][\p{L}]+)*$/u;
const clean = (value: string) => value.trim().split(/\s+/).join(" ");

/** Same rules as the backend (app/schemas/auth.py), checked here first for quick feedback. */
function validate(values: Record<Field, string>): Partial<Record<Field, string>> {
  const errors: Partial<Record<Field, string>> = {};
  const first = clean(values.firstName);
  const last = clean(values.lastName);
  if (!first) errors.firstName = "Enter your first name.";
  else if (first.length < 2 || !NAME.test(first)) errors.firstName = "Use letters only, at least 2.";
  if (!last) errors.lastName = "Enter your last name.";
  else if (last.length < 2 || !NAME.test(last)) errors.lastName = "Use letters only, at least 2.";
  const email = values.email.trim().toLowerCase();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) errors.email = "Enter a valid email address.";
  else if (!email.endsWith(`@${UNIVERSITY_DOMAIN}`) && !email.endsWith(`.${UNIVERSITY_DOMAIN}`))
    errors.email = `Use your KBTU email (@${UNIVERSITY_DOMAIN}).`;
  if (values.password.length < 8) errors.password = "Use at least 8 characters.";
  else if (!/[A-Za-z]/.test(values.password) || !/\d/.test(values.password))
    errors.password = "Use at least one letter and one number.";
  if (values.confirm !== values.password) errors.confirm = "The passwords do not match.";
  return errors;
}

export function formatDeadline(iso: string): string {
  return new Date(iso).toLocaleString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Almaty",
  });
}

export default function RegisterPage() {
  const { register, status } = useAuth();
  const navigate = useNavigate();
  const [values, setValues] = useState<Record<Field, string>>({ firstName: "", lastName: "", email: "", password: "", confirm: "" });
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  // Set just before a successful registration, so the redirect below carries the welcome message.
  const justRegistered = useRef(false);
  const applications = useApi(api.applications);

  if (status === "signed-in") {
    return <Navigate to={ROUTES.student.home} replace state={justRegistered.current ? { welcome: true } : undefined} />;
  }

  const set = (field: Field) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setValues((current) => ({ ...current, [field]: event.target.value }));

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const found = validate(values);
    setErrors(found);
    setFormError(null);
    if (Object.keys(found).length > 0) return;

    setSubmitting(true);
    try {
      justRegistered.current = true;
      await register(`${clean(values.firstName)} ${clean(values.lastName)}`, values.email.trim(), values.password);
      navigate(ROUTES.student.home, { replace: true, state: { welcome: true } });
    } catch (error) {
      justRegistered.current = false;
      setFormError(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  if (applications.data && !applications.data.open) {
    return (
      <AuthLayout title="Applications are closed" subtitle="The UniDorm pilot no longer accepts new students.">
        <div className="flex flex-col gap-5">
          <FormMessage tone="info">
            Registration closed
            {applications.data.close_at ? ` on ${formatDeadline(applications.data.close_at)}` : ""}. If you already
            have an account, sign in to see your room and roommates.
          </FormMessage>
          <Link to={ROUTES.auth.login} className="text-center font-semibold text-accent hover:underline">
            Sign in
          </Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Create your account" subtitle="For KBTU students who apply for a room in Jastar City.">
      <form className="flex flex-col gap-5" onSubmit={onSubmit} noValidate>
        {formError && <FormMessage tone="danger">{formError}</FormMessage>}
        <div className="grid gap-5 sm:grid-cols-2">
          <Input id="register-first-name" label="First name" autoComplete="given-name" placeholder="Aliya"
            value={values.firstName} onChange={set("firstName")} error={errors.firstName} />
          <Input id="register-last-name" label="Last name" autoComplete="family-name" placeholder="Serikova"
            value={values.lastName} onChange={set("lastName")} error={errors.lastName} />
        </div>
        <Input id="register-email" label="Email" type="email" autoComplete="email" placeholder="name@kbtu.kz"
          hint="Only KBTU emails (@kbtu.kz) can register."
          value={values.email} onChange={set("email")} error={errors.email} />
        <Input id="register-password" label="Password" type="password" autoComplete="new-password"
          hint="At least 8 characters, with a letter and a number." value={values.password}
          onChange={set("password")} error={errors.password} />
        <Input id="register-confirm" label="Repeat password" type="password" autoComplete="new-password"
          value={values.confirm} onChange={set("confirm")} error={errors.confirm} />
        <p className="text-xs text-muted">
          We keep your name, KBTU email and questionnaire answers only to find roommates in this pilot. The KBTU Housing
          Office can see them. Passwords are stored only as a secure hash, so nobody can read them.
        </p>
        <Button type="submit" size="lg" fullWidth loading={submitting}>
          Create account
        </Button>
        <p className="text-center text-sm text-muted">
          Already registered?{" "}
          <Link to={ROUTES.auth.login} className="font-semibold text-accent hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
