import { BookCheck, Ban, Handshake } from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { FactBank } from "./components/FactBank";
import { Guardrails } from "./components/Guardrails";
import { SignedOff } from "./components/SignedOff";

export default function EvidencePage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
      <PageHeader
        title="Evidence"
        description="What your resumes are built from: facts every bullet cites, skills you signed off on, and phrases that must never appear."
      />
      <Tabs defaultValue="facts" className="mt-6">
        <TabsList>
          <TabsTrigger value="facts">
            <BookCheck /> Fact bank
          </TabsTrigger>
          <TabsTrigger value="signed">
            <Handshake /> Signed off
          </TabsTrigger>
          <TabsTrigger value="deny">
            <Ban /> Never-claim list
          </TabsTrigger>
        </TabsList>
        <TabsContent value="facts" className="mt-5">
          <FactBank />
        </TabsContent>
        <TabsContent value="signed" className="mt-5">
          <SignedOff />
        </TabsContent>
        <TabsContent value="deny" className="mt-5">
          <Guardrails />
        </TabsContent>
      </Tabs>
    </div>
  );
}
