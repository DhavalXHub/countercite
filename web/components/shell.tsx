"use client";

import { AppShell } from "@astryxdesign/core/AppShell";
import { Button } from "@astryxdesign/core/Button";
import { LinkProvider } from "@astryxdesign/core/Link";
import { HStack } from "@astryxdesign/core/HStack";
import { Theme } from "@astryxdesign/core/theme";
import { TopNav, TopNavHeading, TopNavItem } from "@astryxdesign/core/TopNav";
import NextLink from "next/link";
import { usePathname } from "next/navigation";
import { authClient } from "@/lib/auth-client";
import "@/lib/countercite.css";
import { counterciteTheme as theme } from "@/lib/countercite";

const VIEWS = [
  ["/", "Ask"],
  ["/search", "Search"],
  ["/library", "Library"],
  ["/compare", "Compare"],
  ["/contradictions", "Contradictions"],
  ["/evaluation", "Evaluation"],
] as const;

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const { data: session, isPending } = authClient.useSession();
  return (
    <Theme theme={theme}>
      <LinkProvider component={NextLink}>
        <AppShell
          height="auto"
          variant="section"
          topNav={
            <TopNav
              label="Main"
              heading={<TopNavHeading heading="Countercite" headingHref="/" />}
              startContent={VIEWS.map(([href, label]) => (
                <TopNavItem key={href} href={href} label={label} isSelected={path === href} />
              ))}
              endContent={
                isPending ? null : session ? (
                  <HStack gap={2} vAlign="center">
                    <TopNavItem href="/account" label={session.user.name} isSelected={path === "/account"} />
                    <Button label="Sign out" variant="ghost" onClick={() => authClient.signOut().then(() => location.reload())} />
                  </HStack>
                ) : (
                  <Button label="Sign in" onClick={() => authClient.signIn.social({ provider: "github", callbackURL: "/" })} />
                )
              }
            />
          }
        >
          {children}
          <div className="foot">
            <a href="/privacy">Privacy: what is stored and who sees your questions</a>
          </div>
        </AppShell>
      </LinkProvider>
    </Theme>
  );
}
