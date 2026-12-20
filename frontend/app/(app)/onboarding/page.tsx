'use client';
import { useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, ErrorState, FormField, Input, PageHeader, SkeletonRows, useToast } from '@/components/shared';
import { endpoints, qk } from '@/lib/api/endpoints';
import { errorMessage } from '@/lib/api/errors';

const GH = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/;

export default function OnboardingPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const toast = useToast();
  const profile = useQuery({ queryKey: ['profile'], queryFn: endpoints.profile });
  const [displayName, setDisplayName] = useState('');
  const [headline, setHeadline] = useState('');
  const [github, setGithub] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!profile.data) return;
    setDisplayName(profile.data.display_name ?? '');
    setHeadline(profile.data.headline ?? '');
    setGithub(profile.data.github_username ?? '');
  }, [profile.data]);

  const save = useMutation({
    mutationFn: () => endpoints.updateProfile({ display_name: displayName.trim(), headline: headline.trim(), github_username: github.trim() || null }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.me });
      toast('Profile saved.', 'success');
      router.push('/repositories');
    },
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    const next: Record<string, string> = {};
    if (!displayName.trim()) next.displayName = 'Enter the name to show on your record.';
    if (headline.length > 160) next.headline = 'Keep the headline under 160 characters.';
    if (github && !GH.test(github.trim())) next.github = 'GitHub usernames use letters, numbers and single hyphens.';
    setErrors(next);
    if (Object.keys(next).length === 0) save.mutate();
  }

  return (
    <div className="page">
      <PageHeader eyebrow="Step 1 of 2 · Profile" title="Set up your record" description="This is how your name appears on your record and any portfolio you choose to publish. Next you will import a repository." />
      <div className="grid-12 mt-10">
        <div className="col-span-4 md:col-span-6">
          {profile.isLoading ? <SkeletonRows rows={3} label="Loading profile" /> : profile.isError ? <ErrorState error={profile.error} onRetry={() => profile.refetch()} /> : (
            <form onSubmit={submit} noValidate className="space-y-6">
              <FormField label="Display name" error={errors.displayName}>
                <Input autoComplete="name" value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
              </FormField>
              <FormField label="Headline" optional hint="One line, e.g. “Backend developer, final-year CS student”." error={errors.headline}>
                <Input value={headline} maxLength={200} onChange={(e) => setHeadline(e.target.value)} />
              </FormField>
              <FormField label="GitHub username" optional hint="Used to match your commits when attributing evidence. SkillVault does not connect to your GitHub account." error={errors.github}>
                <Input value={github} autoCapitalize="none" spellCheck={false} className="font-mono" onChange={(e) => setGithub(e.target.value)} />
              </FormField>
              {save.isError && <p role="alert" className="border-l-2 border-error pl-3 text-sm text-error">{errorMessage(save.error)}</p>}
              <div className="flex gap-3">
                <Button type="submit" pending={save.isPending} pendingLabel="Saving…">Save and continue</Button>
                <Button variant="ghost" onClick={() => router.push('/dashboard')}>Skip for now</Button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
