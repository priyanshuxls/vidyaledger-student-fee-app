export type Role = 'admin' | 'owner' | 'accountant' | 'viewer';
export type SchoolBoard = 'CBSE' | 'ICSE' | 'STATE_BOARD' | 'IB' | 'UNIVERSITY' | 'OTHER';

export interface StaffInvite {
  id: string;
  email: string;
  role: 'accountant' | 'viewer';
  schoolIds: string[];
  status: 'PENDING' | 'ACCEPTED';
  invitedBy: string;
  createdAt: string;
}

export interface School {
  id: string;
  schoolCode: string;
  name: string;
  board: SchoolBoard;
  affiliationNo?: string;
  principalName?: string;
  email?: string;
  phone?: string;
  address?: string;
  city?: string;
  state?: string;
  academicYear: string;
  isActive: boolean;
  studentCount?: number;
  courseCount?: number;
  totalCollected?: number;
  totalOutstanding?: number;
  createdAt?: string;
}

export interface UserProfile {
  uid: string;
  email: string;
  displayName: string;
  photoURL?: string;
  role: Role;
  schoolIds?: string[];
  createdAt: string;
  updatedAt: string;
}

export interface Department {
  id: string;
  schoolId?: string;
  code: string;
  name: string;
  headName?: string;
  isActive: boolean;
}

export interface AcademicTerm {
  id: string;
  schoolId?: string;
  code: string;
  name: string;
  startDate: string;
  endDate: string;
  feeDueDate: string;
  isActive: boolean;
}

export interface Course {
  id: string;
  schoolId?: string;
  courseCode: string;
  title: string;
  departmentId: string;
  departmentCode?: string;
  departmentName?: string;
  credits: number;
  tuitionFee: number;
  maxCapacity: number;
  enrolledCount?: number;
  seatsRemaining?: number;
  isActive: boolean;
}

export interface Student {
  id: string;
  schoolId?: string;
  studentCode: string;
  fullName: string;
  email: string;
  phone?: string;
  city?: string;
  dob?: string;
  departmentId: string;
  departmentCode?: string;
  departmentName?: string;
  status: 'ACTIVE' | 'GRADUATED' | 'SUSPENDED' | 'WITHDRAWN';
  enrollmentCount?: number;
  totalBilled?: number;
  totalPaid?: number;
  balanceDue?: number;
}

export interface Enrollment {
  id: string;
  schoolId?: string;
  studentId: string;
  courseId: string;
  termId: string;
  status: 'ENROLLED' | 'COMPLETED' | 'DROPPED' | 'WAITLISTED';
  enrolledAt: string;
  studentCode?: string;
  studentName?: string;
  courseCode?: string;
  courseTitle?: string;
  termCode?: string;
}

export interface FeeInvoice {
  id: string;
  schoolId?: string;
  invoiceNumber: string;
  enrollmentId: string;
  studentId: string;
  courseId: string;
  termId: string;
  studentCode?: string;
  studentName?: string;
  studentEmail?: string;
  courseCode?: string;
  courseTitle?: string;
  departmentCode?: string;
  termCode?: string;
  baseAmount: number;
  discountAmount: number;
  taxAmount: number;
  totalAmount: number;
  amountPaid: number;
  balanceDue: number;
  dueDate: string;
  daysOverdue?: number;
  agingBucket?: string;
  status: 'PENDING' | 'PARTIAL' | 'PAID' | 'OVERDUE' | 'CANCELLED';
  createdAt: string;
}

export interface Payment {
  id: string;
  schoolId?: string;
  receiptNumber: string;
  invoiceId: string;
  studentId: string;
  studentCode?: string;
  studentName?: string;
  studentEmail?: string;
  invoiceNumber?: string;
  courseCode?: string;
  courseTitle?: string;
  termCode?: string;
  amount: number;
  paymentMethod: 'UPI' | 'CARD' | 'BANK_TRANSFER' | 'CASH' | 'CHEQUE';
  transactionRef: string;
  paymentStatus: 'SUCCESS' | 'FAILED' | 'REFUNDED';
  notes?: string;
  paidAt: string;
  recordedBy: string;
}

export interface AuditLog {
  id: string;
  schoolId?: string;
  entityType: string;
  entityId: string;
  action: string;
  summary: string;
  actorUid: string;
  actorEmail: string;
  createdAt: string;
}

export interface DashboardData {
  kpis: {
    activeStudents: number;
    totalStudents: number;
    activeCourses: number;
    totalEnrollments: number;
    totalBilled: number;
    totalCollected: number;
    totalOutstanding: number;
    collectionRate: number;
    overdueCount: number;
    overdueAmount: number;
  };
  aging: { bucket: string; amount: number }[];
  departmentRevenue: {
    code: string;
    department: string;
    billed: number;
    collected: number;
    outstanding: number;
  }[];
  paymentMethods: { method: string; amount: number }[];
  monthlyTrend: { month: string; collected: number }[];
  courseFill: {
    id: string;
    courseCode: string;
    title: string;
    departmentCode: string;
    enrolled: number;
    capacity: number;
    fillPct: number;
  }[];
  recentPayments: Payment[];
  terms: AcademicTerm[];
}
