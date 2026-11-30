import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { Dashboard } from "./pages/Dashboard";
import { Reference } from "./pages/Reference";
import { Assets } from "./pages/Assets";
import { Analysis } from "./pages/ComingSoon";
import { Matching } from "./pages/Matching";
import { Editor } from "./pages/Editor";
import { Export } from "./pages/Export";
import { Settings } from "./pages/Settings";

const client = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

export default function App() {
  return (
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/reference" element={<Reference />} />
            <Route path="/assets" element={<Assets />} />
            <Route path="/analysis" element={<Analysis />} />
            <Route path="/matching" element={<Matching />} />
            <Route path="/editor" element={<Editor />} />
            <Route path="/export" element={<Export />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
