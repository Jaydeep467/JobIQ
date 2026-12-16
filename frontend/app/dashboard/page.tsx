
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

type User = {
  id: number;
  email: string;
  full_name: string;
  created_at: string;
};

type Resume = {
  id: number;
  filename: string;
  created_at: string;
};

const navigation = [
  { name: "Overview", icon: "▦" },
  { name: "My Resumes", icon: "▤" },
  { name: "Saved Jobs", icon: "▣" },
  { name: "Match History", icon: "◷" },
];

export default function DashboardPage() {
  const router = useRouter();

  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeSection, setActiveSection] = useState("Overview");
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [uploadSuccess, setUploadSuccess] = useState("");
  const [deletingResumeId, setDeletingResumeId] = useState<number | null>(null);

  useEffect(() => {
    async function loadCurrentUser() {
      const token = localStorage.getItem("access_token");

      if (!token) {
        router.push("/login");
        return;
      }

      try {
        const response = await fetch("http://127.0.0.1:8000/auth/me", {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (!response.ok) {
          localStorage.removeItem("access_token");
          router.push("/login");
          return;
        }

        const data = await response.json();
        setUser(data);
        const resumesResponse = await fetch(
          "http://127.0.0.1:8000/resumes/",
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          }
        );

        if (resumesResponse.ok) {
          const resumesData: Resume[] = await resumesResponse.json();
          setResumes(resumesData);
        }
      } catch (error) {
        console.error("Could not load current user:", error);
      } finally {
        setLoading(false);
      }
    }

    loadCurrentUser();
  }, [router]);

  function handleLogout() {
    localStorage.removeItem("access_token");
    router.push("/login");
  }

  async function handleResumeUpload(
    event: React.ChangeEvent<HTMLInputElement>
  ) {
    const file = event.target.files?.[0];

    if (!file) return;

    setUploadError("");
    setUploadSuccess("");

    const token = localStorage.getItem("access_token");

    if (!token) {
      router.push("/login");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    setUploading(true);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/resumes/upload",
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
          body: formData,
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Resume upload failed.");
      }

      setUploadSuccess("Resume uploaded successfully!");

      const resumesResponse = await fetch(
        "http://127.0.0.1:8000/resumes/",
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      if (resumesResponse.ok) {
        const resumesData: Resume[] = await resumesResponse.json();
        setResumes(resumesData);
      }
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "Something went wrong."
      );
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  async function handleResumeDelete(resumeId: number) {
    const confirmed = window.confirm(
      "Are you sure you want to delete this resume?"
    );

    if (!confirmed) return;

    const token = localStorage.getItem("access_token");

    if (!token) {
      router.push("/login");
      return;
    }

    setDeletingResumeId(resumeId);
    setUploadError("");
    setUploadSuccess("");

    try {
      const response = await fetch(
        `http://127.0.0.1:8000/resumes/${resumeId}`,
        {
          method: "DELETE",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Could not delete resume.");
      }

      setResumes((currentResumes) =>
        currentResumes.filter((resume) => resume.id !== resumeId)
      );

      setUploadSuccess("Resume deleted successfully!");
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "Something went wrong."
      );
    } finally {
      setDeletingResumeId(null);
    }
  }

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50">
        <p className="text-sm text-slate-500">
          Loading your dashboard...
        </p>
      </main>
    );
  }

  if (!user) {
    return null;
  }

  const firstName = user.full_name.split(" ")[0] || "there";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 md:flex">
      {/* Sidebar */}
      <aside className="flex w-full flex-col bg-slate-950 text-white md:min-h-screen md:w-64 md:shrink-0">
        <div className="border-b border-slate-800 px-6 py-6">
          <h1 className="text-2xl font-bold tracking-tight">
            Job<span className="text-blue-400">IQ</span>
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Your career workspace
          </p>
        </div>

        <div className="px-4 py-6">
          <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-widest text-slate-500">
            Workspace
          </p>

          <nav className="flex gap-2 overflow-x-auto md:flex-col">
            {navigation.map((item) => {
              const isActive = activeSection === item.name;

              return (
                <button
                  key={item.name}
                  onClick={() => setActiveSection(item.name)}
                  className={`flex shrink-0 items-center gap-3 rounded-lg px-3 py-3 text-left text-sm font-medium transition ${
                    isActive
                      ? "bg-blue-600 text-white"
                      : "text-slate-400 hover:bg-slate-800 hover:text-white"
                  }`}
                >
                  <span className="text-lg">{item.icon}</span>
                  {item.name}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="mt-auto hidden border-t border-slate-800 p-4 md:block">
          <div className="flex items-center gap-3 rounded-lg bg-slate-900 p-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-600 font-semibold">
              {firstName.charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">
                {user.full_name}
              </p>
              <p className="truncate text-xs text-slate-400">
                {user.email}
              </p>
            </div>
          </div>
        </div>
      </aside>

      {/* Main workspace */}
      <main className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-5 lg:px-10">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              JobIQ Workspace
            </p>
            <h2 className="mt-1 text-xl font-bold">
              {activeSection}
            </h2>
          </div>

          <button
            onClick={handleLogout}
            className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold transition hover:bg-slate-100"
          >
            Log out
          </button>
        </header>

        <div className="mx-auto max-w-7xl space-y-8 p-6 lg:p-10">
          {activeSection === "Overview" ? (
            <>
              {/* Welcome */}
              <section>
                <h1 className="text-3xl font-bold tracking-tight">
                  Good to see you, {firstName}! 👋
                </h1>
                <p className="mt-2 text-slate-500">
                  Here&apos;s an overview of your job search journey.
                </p>
              </section>

              {/* Statistics */}
              <section>
                <div className="mb-4">
                  <h3 className="text-lg font-semibold">
                    Your activity
                  </h3>
                  <p className="mt-1 text-sm text-slate-500">
                    A snapshot of your JobIQ workspace.
                  </p>
                </div>

                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  {[
                    {
                      label: "My Resumes",
                      value: "0",
                      icon: "▤",
                      description: "Uploaded resumes",
                    },
                    {
                      label: "Saved Jobs",
                      value: "0",
                      icon: "▣",
                      description: "Tracked opportunities",
                    },
                    {
                      label: "Total Matches",
                      value: "0",
                      icon: "◎",
                      description: "Resume analyses",
                    },
                    {
                      label: "Average Match",
                      value: "—",
                      icon: "↗",
                      description: "Across all matches",
                    },
                  ].map((stat) => (
                    <div
                      key={stat.label}
                      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                    >
                      <div className="flex items-center justify-between">
                        <p className="text-sm font-medium text-slate-500">
                          {stat.label}
                        </p>
                        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-lg text-blue-600">
                          {stat.icon}
                        </span>
                      </div>
                      <p className="mt-5 text-3xl font-bold">
                        {stat.value}
                      </p>
                      <p className="mt-1 text-xs text-slate-400">
                        {stat.description}
                      </p>
                    </div>
                  ))}
                </div>
              </section>

              {/* Main content panels */}
              <section className="grid gap-6 xl:grid-cols-3">
                <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm xl:col-span-2">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-lg font-semibold">
                        Recent activity
                      </h3>
                      <p className="mt-1 text-sm text-slate-500">
                        Your latest resume and job matches.
                      </p>
                    </div>
                    <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-500">
                      Recent
                    </span>
                  </div>

                  <div className="flex min-h-52 flex-col items-center justify-center text-center">
                    <div className="flex h-14 w-14 items-center justify-center rounded-full bg-blue-50 text-2xl text-blue-600">
                      ◷
                    </div>
                    <h4 className="mt-4 font-semibold">
                      No activity yet
                    </h4>
                    <p className="mt-2 max-w-sm text-sm text-slate-500">
                      Your job search activity will appear here once you
                      start uploading resumes and matching jobs.
                    </p>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                  <h3 className="text-lg font-semibold">
                    Getting started
                  </h3>
                  <p className="mt-1 text-sm text-slate-500">
                    Your next steps with JobIQ.
                  </p>

                  <div className="mt-6 space-y-5">
                    {[
                      "Upload your resume",
                      "Save a job description",
                      "Analyze your match score",
                    ].map((step, index) => (
                      <div key={step} className="flex items-start gap-3">
                        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-blue-50 text-xs font-bold text-blue-600">
                          {index + 1}
                        </span>
                        <p className="pt-1 text-sm font-medium text-slate-700">
                          {step}
                        </p>
                      </div>
                    ))}
                  </div>

                  <div className="mt-7 rounded-lg bg-blue-50 p-4">
                    <p className="text-sm font-semibold text-blue-900">
                      Your journey starts here.
                    </p>
                    <p className="mt-1 text-xs leading-5 text-blue-700">
                      Get organized and make every application count.
                    </p>
                  </div>
                </div>
              </section>

              {/* Account information */}
              <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <h3 className="font-semibold">Account information</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Your currently signed-in account.
                </p>
                <div className="mt-5 grid gap-4 sm:grid-cols-2">
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                      Full name
                    </p>
                    <p className="mt-1 text-sm font-medium">
                      {user.full_name}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                      Email address
                    </p>
                    <p className="mt-1 text-sm font-medium">
                      {user.email}
                    </p>
                  </div>
                </div>
              </section>
            </>
          ) : activeSection === "My Resumes" ? (
            <section className="space-y-6">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div>
                  <h3 className="text-lg font-semibold">Your resumes</h3>
                  <p className="mt-1 text-sm text-slate-500">
                    Upload and manage your resumes in one place.
                  </p>
                </div>

                <label className="inline-flex cursor-pointer items-center justify-center rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700">
                  {uploading ? "Uploading..." : "Upload resume"}
                  <input
                    type="file"
                    accept=".pdf,.docx"
                    className="hidden"
                    onChange={handleResumeUpload}
                    disabled={uploading}
                  />
                </label>
              </div>

              {uploadError && (
                <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                  {uploadError}
                </div>
              )}

              {uploadSuccess && (
                <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700">
                  {uploadSuccess}
                </div>
              )}

              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                {resumes.length === 0 ? (
                  <div className="py-12 text-center">
                    <div className="text-4xl">📄</div>
                    <h4 className="mt-4 font-semibold">No resumes uploaded yet</h4>
                    <p className="mt-2 text-sm text-slate-500">
                      Upload a PDF or DOCX resume to get started.
                    </p>
                  </div>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {resumes.map((resume) => (
                      <div
                        key={resume.id}
                        className="flex flex-col justify-between gap-3 py-4 sm:flex-row sm:items-center"
                      >
                        <div>
                          <p className="font-semibold text-slate-800">
                            {resume.filename}
                          </p>
                          <p className="mt-1 text-xs text-slate-400">
                            Uploaded{" "}
                            {new Date(resume.created_at).toLocaleDateString()}
                          </p>
                        </div>
                        <button
                          onClick={() => handleResumeDelete(resume.id)}
                          disabled={deletingResumeId === resume.id}
                          className="rounded-lg border border-red-200 px-4 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          {deletingResumeId === resume.id ? "Deleting..." : "Delete"}
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>
          ) : (
            <section className="rounded-xl border border-slate-200 bg-white p-10 text-center shadow-sm">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-blue-50 text-2xl text-blue-600">
                {navigation.find((item) => item.name === activeSection)?.icon}
              </div>
              <h3 className="mt-5 text-xl font-bold">
                {activeSection}
              </h3>
              <p className="mx-auto mt-2 max-w-md text-sm text-slate-500">
                This section is coming soon. We&apos;ll connect it to your
                JobIQ backend as we build each feature.
              </p>
              <button
                onClick={() => setActiveSection("Overview")}
                className="mt-6 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700"
              >
                Back to overview
              </button>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}
