import {
  AlertTriangle,
  BookOpen,
  Calendar,
  Code,
  FileText,
  Mail,
  Scale,
  Shield,
  ShieldCheck,
  UserCheck,
  Users,
} from 'lucide-react';
import { Link } from 'react-router-dom';

import MaskedEmail from '../components/MaskedEmail';
import SEO from '../components/SEO';

const Terms = () => {
  return (
    <>
      <SEO
        title='Terms of Service | Divemap'
        description='The Divemap Terms of Service: accounts, community guidelines, safety disclaimers, and the open licenses (ODbL 1.0 for data, CC BY-SA 4.0 for text and photos) that apply to Divemap dive-site data.'
      />
      <div className='max-w-4xl mx-auto'>
        <div className='bg-white dark:bg-slate-800 rounded-lg shadow-lg border border-gray-100 dark:border-slate-700 p-8'>
          <div className='prose prose-blue dark:prose-invert max-w-none'>
            <div className='text-center mb-8 not-prose'>
              <div className='flex justify-center items-center mb-4'>
                <h1 className='text-4xl font-bold text-gray-900 dark:text-white'>
                  Terms of Service
                </h1>
              </div>
              <p className='text-xl text-gray-600 dark:text-gray-400'>
                The rules for using Divemap, and the license for its dive-site data
              </p>
              <p className='text-sm text-gray-500 mt-2 dark:text-gray-500'>
                Last updated: December 27, 2026
              </p>
            </div>

            {/* The short version */}
            <section className='not-prose mb-8'>
              <div className='flex items-start mb-6'>
                <BookOpen className='h-6 w-6 text-blue-600 mr-3 mt-1 flex-shrink-0' />
                <div>
                  <h2 className='text-lg font-semibold text-blue-900 dark:text-blue-300 mb-2'>
                    The short version
                  </h2>
                  <p className='text-blue-800 dark:text-blue-200'>
                    These terms cover the basics: use Divemap respectfully, only submit content you
                    have the rights to, and treat dive-site positions as approximate. The part most
                    people ask about is the data license, described in section 3.
                  </p>
                </div>
              </div>

              <div className='bg-blue-50 dark:bg-blue-900/20 p-6 rounded-lg'>
                <ul className='list-disc pl-5 space-y-2 text-blue-800 dark:text-blue-200 text-sm'>
                  <li>
                    Divemap&apos;s structured data (dive sites, centers, routes, public dive
                    observations, shared lists, and trips) is published under{' '}
                    <a
                      href='https://opendatacommons.org/licenses/odbl/1-0/'
                      target='_blank'
                      rel='noopener noreferrer'
                      className='underline hover:opacity-80'
                    >
                      ODbL 1.0
                    </a>
                    : anyone may use it, including commercially, with attribution; publicly shared
                    modified versions must be offered under the same license.
                  </li>
                  <li>
                    Descriptions, comments, and photos are published under{' '}
                    <a
                      href='https://creativecommons.org/licenses/by-sa/4.0/'
                      target='_blank'
                      rel='noopener noreferrer'
                      className='underline hover:opacity-80'
                    >
                      CC BY-SA 4.0
                    </a>
                    : they may be used and adapted, including commercially, with attribution, and
                    adaptations must carry the same license.
                  </li>
                  <li>
                    By creating an account and contributing content, you accept these terms and
                    license your contributions under those same licenses. Anyone may build on and
                    edit your contributions afterwards, without asking you first.
                  </li>
                  <li>
                    Dive-site positions are community-submitted single points. You may use them to
                    navigate to sites, but accuracy depends on the contributor, and any diver can
                    improve a position that looks off.
                  </li>
                  <li>
                    Your personal data and private dive logs are not part of the licensed data; they
                    are covered by our{' '}
                    <Link to='/privacy' className='underline hover:opacity-80'>
                      Privacy Policy
                    </Link>
                    .
                  </li>
                </ul>
              </div>
            </section>

            {/* 1. About These Terms */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <FileText className='h-6 w-6 text-blue-600 mr-3' />
                1. About These Terms
              </h2>
              <p>
                These terms govern your use of Divemap, the diving platform at{' '}
                <a
                  href='https://divemap.blue'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='underline hover:opacity-80'
                >
                  divemap.blue
                </a>
                , including its website, mobile apps, and public API. By creating an account or
                using the service, you agree to them. They apply alongside our{' '}
                <Link to='/privacy' className='underline hover:opacity-80'>
                  Privacy Policy
                </Link>
                , which explains how we handle personal data. If you do not agree with these terms,
                please do not use the service.
              </p>
            </section>

            {/* 2. Your Account */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <UserCheck className='h-6 w-6 text-blue-600 mr-3' />
                2. Your Account
              </h2>
              <p>
                Use a valid email address you control, keep your credentials safe, and do not share
                your account with others. You are responsible for the activity that happens under
                your account. Do not impersonate other people or organizations, and do not create
                accounts for the purpose of abusing the platform.
              </p>
            </section>

            {/* 3. Content and the Data License */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <Scale className='h-6 w-6 text-blue-600 mr-3' />
                3. Content and the Data License
              </h2>

              <h3>3.1 The license you give Divemap</h3>
              <p>
                When you submit content to Divemap, such as dive sites, positions, descriptions,
                photos and other media, comments, ratings, and lists, you grant Divemap a
                non-exclusive, worldwide, royalty-free license to host, store, reproduce, display,
                publish, adapt, and distribute that content as needed to operate, maintain, and
                promote the service, including its booking and other commercial features. This
                license exists so the platform can work; it does not transfer ownership of your
                content to us.
              </p>

              <h3>3.2 The license the world gets: the Divemap Database (ODbL)</h3>
              <p>
                The Divemap Database, meaning the platform&apos;s structured data, is published
                under the{' '}
                <a
                  href='https://opendatacommons.org/licenses/odbl/1-0/'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='underline hover:opacity-80'
                >
                  Open Database License (ODbL) 1.0
                </a>
                .
              </p>
              <p>
                This covers dive sites (names, positions, access instructions, depths, difficulty,
                marine life notes, safety information, tags, and aliases), diving centers
                (locations, services, amenities, and contact details), dive routes and their
                geometry, public dive log observations (conditions, visibility, and water
                temperature), star ratings, shared site lists, dive trips with their schedules and
                pricing, and the diving organization directory.
              </p>
              <p>In plain terms, anyone may:</p>
              <ul>
                <li>
                  <strong>Share</strong>: copy and redistribute the database in any medium or
                  format, commercially or non-commercially.
                </li>
                <li>
                  <strong>Adapt</strong>: create derivative databases, for example by adding sites,
                  correcting positions, or combining the data with other sources.
                </li>
                <li>
                  <strong>Build products</strong>: make websites, apps, printed maps, or books from
                  the data and license those products however they like.
                </li>
              </ul>
              <p>Under these conditions:</p>
              <ul>
                <li>
                  <strong>Attribute</strong>: credit &quot;© Divemap and its contributors&quot;,
                  link to divemap.blue, and indicate where others can obtain the database.
                </li>
                <li>
                  <strong>Share-alike</strong>: if you publicly use a modified version of the
                  database (a Derivative Database), you must offer it under ODbL 1.0 too.
                </li>
                <li>
                  <strong>Keep the license visible</strong>: include the ODbL notice so others know
                  their rights.
                </li>
              </ul>
              <p>
                The full license text is authoritative and available at{' '}
                <a
                  href='https://opendatacommons.org/licenses/odbl/1-0/'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='underline hover:opacity-80'
                >
                  opendatacommons.org/licenses/odbl/1-0
                </a>
                . Crediting the individual mapper shown on a site page as &quot;Mapped by&quot; is
                welcome but not required.
              </p>

              <h3>3.3 The license the world gets: descriptions and media (CC BY-SA)</h3>
              <p>
                Descriptions, comments and reviews, photos and other media, trip descriptions, and
                other creative contributions are published under the{' '}
                <a
                  href='https://creativecommons.org/licenses/by-sa/4.0/'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='underline hover:opacity-80'
                >
                  Creative Commons Attribution-ShareAlike 4.0 International license (CC BY-SA 4.0)
                </a>
                . Anyone may copy, redistribute, and adapt them, including commercially, with
                attribution, and adaptations must be licensed under the same terms.
              </p>

              <h3>3.4 Commercial use</h3>
              <p>
                Commercial use is welcome under both licenses, as long as the attribution and
                share-alike conditions are met. If your project cannot meet those conditions, for
                example because you need a fully proprietary copy of the database, contact{' '}
                <MaskedEmail email='privacy@divemap.blue' className='underline hover:opacity-80' />{' '}
                to discuss a separate license.
              </p>

              <h3>3.5 Content you submit from now on</h3>
              <p>
                By creating an account, or by submitting content, you license your contributions as
                part of the openly licensed Divemap Database: structured data under ODbL 1.0, and
                descriptions, photos, and other creative content under CC BY-SA 4.0. This applies in
                addition to the service license in section 3.1.
              </p>

              <h3>3.6 Community editing</h3>
              <p>
                Divemap data is maintained like a wiki. You may edit and improve any dive site,
                diving center, or route without asking the original contributor for permission. When
                you save an edit, you license it under the terms in this section, and by
                contributing you accept that others may build on and modify your work in turn.
              </p>

              <h3>3.7 Content contributed earlier</h3>
              <p>
                Data and content contributed before December 27, 2026 is offered as part of the
                Divemap Database under the same licenses. If you contributed before this date and
                prefer that your content not be included under these terms, contact us at{' '}
                <MaskedEmail email='privacy@divemap.blue' className='underline hover:opacity-80' />{' '}
                and we will remove it from the licensed database.
              </p>

              <h3>3.8 You keep your rights</h3>
              <p>
                The licenses above are non-exclusive. You retain all rights in your content and may
                publish it elsewhere, including under different terms.
              </p>

              <h3>3.9 What these licenses do not cover</h3>
              <p>
                They do not apply to your personal data, account information, private dive logs,
                certifications, gear and medical profiles, direct messages and chats, or booking
                details, which are governed by our{' '}
                <Link to='/privacy' className='underline hover:opacity-80'>
                  Privacy Policy
                </Link>
                . Map tiles, weather forecasts, and other third-party data shown through the
                platform remain under their providers&apos; own terms. They also do not apply to
                Divemap&apos;s source code, which is open source under the{' '}
                <a
                  href='https://github.com/kargig/divemap'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='underline hover:opacity-80'
                >
                  Apache License 2.0
                </a>
                .
              </p>
            </section>

            {/* 4. Acceptable Use */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <Users className='h-6 w-6 text-blue-600 mr-3' />
                4. Acceptable Use
              </h2>
              <ul>
                <li>
                  Only submit content you have the rights to share: your own observations, photos,
                  and writing, or material you are licensed to distribute.
                </li>
                <li>Do not submit content that is unlawful, harassing, misleading, or spam.</li>
                <li>
                  Do not misrepresent dive sites or deliberately add inaccurate data. Mistakes
                  happen; deliberate falsification does not have to.
                </li>
                <li>Do not attempt to access accounts, data, or features that are not yours.</li>
                <li>
                  Automated access, including respectful scraping of public pages, is welcome; see
                  section 6. Do not run it in ways that degrade the service for others.
                </li>
              </ul>
            </section>

            {/* 5. Dive Safety and Data Accuracy */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <AlertTriangle className='h-6 w-6 text-blue-600 mr-3' />
                5. Dive Safety and Data Accuracy
              </h2>
              <p>
                Dive-site positions on Divemap are single points submitted by community members. You
                are welcome to use them to locate and navigate to sites, but we cannot promise that
                a pin is exactly accurate: accuracy depends on the contributor who placed it, and
                pins are not surveyed coordinates or mooring records. Where accuracy matters, verify
                against local knowledge or official charts. If a position looks wrong, you are
                welcome to edit and improve it; coordinates are open to every contributor, and that
                is how the map gets better.
              </p>
              <p>
                Descriptions, depths, difficulties, and other attributes reflect community
                contributions and may be incomplete or out of date.
              </p>
              <p>
                Scuba diving carries inherent risks. Always dive within the limits of your training,
                plan your dives, and verify local conditions with qualified local operators.
              </p>
            </section>

            {/* 6. The API and Automated Access */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <Code className='h-6 w-6 text-blue-600 mr-3' />
                6. The API and Automated Access
              </h2>
              <p>
                Our public API provides read access to the platform&apos;s data without an account;
                documentation is at{' '}
                <Link to='/api-docs' className='underline hover:opacity-80'>
                  /api-docs
                </Link>
                . We also publish a markdown knowledge base for AI agents at{' '}
                <a
                  href='/llms.txt'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='underline hover:opacity-80'
                >
                  /llms.txt
                </a>
                , including full catalogs such as /dive-sites.md, and respectful scraping of public
                pages is fine too. However you collect it, the data carries the same licenses: ODbL
                1.0 for structured data, and CC BY-SA 4.0 for descriptions and media. Keep automated
                requests to a reasonable rate; we may throttle or block traffic that abuses the
                service.
              </p>
            </section>

            {/* 7. Moderation and Termination */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <Shield className='h-6 w-6 text-blue-600 mr-3' />
                7. Moderation and Termination
              </h2>
              <p>
                You can delete your content and close your account at any time from your profile
                settings. We may remove content that violates these terms, the law, or the rights of
                others, and we may suspend or close accounts that abuse the platform, its
                contributors, or its infrastructure. When content is removed at a contributor&apos;s
                request, it is also removed from the licensed database.
              </p>
            </section>

            {/* 8. Disclaimers and Limitation of Liability */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <ShieldCheck className='h-6 w-6 text-blue-600 mr-3' />
                8. Disclaimers and Limitation of Liability
              </h2>
              <p>
                The service and its data are provided &quot;as is&quot; and &quot;as
                available&quot;, without warranties of any kind, express or implied, including
                warranties of fitness for a particular purpose or accuracy of the data. To the
                maximum extent permitted by law, Divemap and its team are not liable for any
                indirect, incidental, or consequential damages, or for losses arising from use of
                the service, its data, or reliance on dive-site information.
              </p>
            </section>

            {/* 9. Changes to These Terms */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <Calendar className='h-6 w-6 text-blue-600 mr-3' />
                9. Changes to These Terms
              </h2>
              <p>
                We may update these terms from time to time. The current version is always available
                on this page, with its last-updated and effective dates shown above. For material
                changes we will notify registered users in-app or by email before they take effect.
                If you continue to use Divemap after changes take effect, you accept the updated
                terms.
              </p>
            </section>

            {/* 10. Contact */}
            <section>
              <h2 className='flex items-center not-prose text-2xl font-bold text-gray-900 dark:text-white mb-6'>
                <Mail className='h-6 w-6 text-blue-600 mr-3' />
                10. Contact
              </h2>
              <p>
                For questions about these terms, the data license, or commercial licensing, contact{' '}
                <MaskedEmail email='privacy@divemap.blue' className='underline hover:opacity-80' />.
                For how we handle personal data, see our{' '}
                <Link to='/privacy' className='underline hover:opacity-80'>
                  Privacy Policy
                </Link>
                .
              </p>
            </section>
          </div>
        </div>
      </div>
    </>
  );
};

export default Terms;
