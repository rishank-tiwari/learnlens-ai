import { Compass } from "lucide-react";
import { Link } from "react-router-dom";
import { buttonClasses, EmptyState } from "@/components/ui";

export function NotFoundPage() {
  return (
    <div className="py-12">
      <EmptyState
        tone="butter" icon={<Compass className="h-6 w-6" />}
        title="We could not find that page"
        description="The link you followed does not match any section in LearnLens AI."
        nextStep="Use the sidebar navigation or return to your Dashboard."
        action={
          <Link
            to="/"
            className={buttonClasses({ variant: "primary", size: "md" })}
          >
            Go to Dashboard
          </Link>
        }
      />
    </div>
  );
}