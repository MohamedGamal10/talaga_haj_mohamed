import { z } from 'zod';

/** Mirrors the backend's password limits (app/auth/passwords.py) and messages (app/errors.py). */
export const MIN_PASSWORD = 8;
export const MAX_PASSWORD = 128;

export const ROLE_LABEL = { admin: 'مدير النظام', accountant: 'محاسب', clerk: 'مدخل بيانات' } as const;
export const ROLES = ['clerk', 'accountant', 'admin'] as const;

const password = z.string()
  .min(MIN_PASSWORD, `كلمة المرور قصيرة جداً (الحد الأدنى ${String(MIN_PASSWORD)} أحرف)`)
  .max(MAX_PASSWORD, `كلمة المرور طويلة جداً (الحد الأقصى ${String(MAX_PASSWORD)} حرفاً)`);
const fullName = z.string().trim().min(1, 'الاسم مطلوب').max(100);
const username = z.string().trim().min(1, 'اسم المستخدم مطلوب').max(80);
const role = z.enum(ROLES, { error: 'اختر الدور' });

export const userCreateSchema = z.object({ full_name: fullName, username, role, password });
/** Edit sends the current username too: the backend's edit takes it, but the page changes only name and role. */
export const userEditSchema = z.object({ full_name: fullName, role });
export const resetSchema = z.object({ new_password: password });
