import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppLayout, ProtectedRoute } from "./components/Layout";
import { ToastProvider } from "./components/ToastContext";
import { AuthProvider } from "./features/auth/AuthContext";
import { AuthPage } from "./features/auth/AuthPage";
import { LandingPage } from "./features/auth/LandingPage";
import { CurriculumViewerPage } from "./features/courses/CurriculumViewerPage";
import { DashboardPage } from "./features/courses/DashboardPage";
import { NewCoursePage } from "./features/courses/NewCoursePage";
import { VersionHistoryPage } from "./features/editor/VersionHistoryPage";
import { GenerationProgressPage } from "./features/generation/GenerationProgressPage";
import { LibraryPage } from "./features/library/LibraryPage";
import { SharedCurriculumPage } from "./features/courses/SharedCurriculumPage";
import { QuestionBankPage } from "./features/tools/QuestionBankPage";
import { ClassroomPage } from "./features/classroom/ClassroomPage";
import { ClassroomJoinPage } from "./features/classroom/ClassroomJoinPage";
import { StudentPortalPage } from "./features/classroom/StudentPortalPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15_000,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <BrowserRouter>
            <AppLayout>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/auth" element={<AuthPage />} />
                <Route path="/share/:token" element={<SharedCurriculumPage />} />
                <Route path="/classroom/join/:inviteToken" element={<ClassroomJoinPage />} />
                <Route
                  path="/question-bank"
                  element={
                    <ProtectedRoute>
                      <QuestionBankPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/classroom"
                  element={
                    <ProtectedRoute>
                      <ClassroomPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/student"
                  element={
                    <ProtectedRoute>
                      <StudentPortalPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/courses/new"
                  element={
                    <ProtectedRoute>
                      <NewCoursePage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/courses/:courseId"
                  element={
                    <ProtectedRoute>
                      <CurriculumViewerPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/courses/:courseId/generate/:runId"
                  element={
                    <ProtectedRoute>
                      <GenerationProgressPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/courses/:courseId/versions"
                  element={
                    <ProtectedRoute>
                      <VersionHistoryPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/library"
                  element={
                    <ProtectedRoute>
                      <LibraryPage />
                    </ProtectedRoute>
                  }
                />
              </Routes>
            </AppLayout>
          </BrowserRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
