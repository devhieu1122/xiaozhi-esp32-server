/* global self, workbox */

// Customize the processing logic for Service Worker installation and activation
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

// CDN resource list
const CDN_CSS = [
  'https://unpkg.com/element-ui@2.15.14/lib/theme-chalk/index.css',
  'https://cdnjs.cloudflare.com/ajax/libs/normalize/8.0.1/normalize.min.css'
];

const CDN_JS = [
  'https://unpkg.com/vue@2.6.14/dist/vue.min.js',
  'https://unpkg.com/vue-router@3.6.5/dist/vue-router.min.js',
  'https://unpkg.com/vuex@3.6.2/dist/vuex.min.js',
  'https://unpkg.com/element-ui@2.15.14/lib/index.js',
  'https://unpkg.com/axios@0.27.2/dist/axios.min.js',
  'https://unpkg.com/opus-decoder@0.7.7/dist/opus-decoder.min.js'
];

// When the Service Worker is injected into the manifest, it will be automatically executed.
const manifest = self.__WB_MANIFEST || [];

//Check if CDN mode is enabled
const isCDNEnabled = manifest.some(entry => 
  entry.url === 'cdn-mode' && entry.revision === 'enabled'
);

console.log(`Service Worker has been initialized, CDN mode: ${isCDNEnabled ? 'Enabled' : 'Disabled'}`);

//Inject workbox related code
importScripts('https://storage.googleapis.com/workbox-cdn/releases/7.0.0/workbox-sw.js');
workbox.setConfig({ debug: false });

//Open workbox
workbox.core.skipWaiting();
workbox.core.clientsClaim();

//Precaching offline pages
const OFFLINE_URL = '/offline.html';
workbox.precaching.precacheAndRoute([
  { url: OFFLINE_URL, revision: null }
]);

// Add an installation completion event handler to display installation messages on the console
self.addEventListener('install', event => {
  if (isCDNEnabled) {
    console.log('Service Worker has been installed and starts caching CDN resources');
  } else {
    console.log('Service Worker is installed, CDN mode is disabled, only local resources are cached');
  }
  
  //Make sure offline pages are cached
  event.waitUntil(
    caches.open('offline-cache').then((cache) => {
      return cache.add(OFFLINE_URL);
    })
  );
});

// Add activation event handler
self.addEventListener('activate', event => {
  console.log('The service worker has been activated and now controls the page');
  
  // Clean old version cache
  event.waitUntil(
    caches.keys().then(cacheNames => {
      return Promise.all(
        cacheNames.filter(cacheName => {
          // Clear cache except current version
          return cacheName.startsWith('workbox-') && !workbox.core.cacheNames.runtime.includes(cacheName);
        }).map(cacheName => {
          return caches.delete(cacheName);
        })
      );
    })
  );
});

// Add a fetch event interceptor to check whether the CDN resource hits the cache
self.addEventListener('fetch', event => {
  //CDN resource cache monitoring is only performed when CDN mode is enabled
  if (isCDNEnabled) {
    const url = new URL(event.request.url);
    
    // For CDN resources, output information about whether the cache is hit.
    if ([...CDN_CSS, ...CDN_JS].includes(url.href)) {
      // Does not interfere with the normal fetch process, only adds logs
      console.log(`请求CDN资源: ${url.href}`);
    }
  }
});

// Only cache CDN resources in CDN mode
if (isCDNEnabled) {
  // Caching CDN CSS resources
  workbox.routing.registerRoute(
    ({ url }) => CDN_CSS.includes(url.href),
    new workbox.strategies.CacheFirst({
      cacheName: 'cdn-stylesheets',
      plugins: [
        new workbox.expiration.ExpirationPlugin({
          maxAgeSeconds: 365 * 24 * 60 * 60, // Increase cache to 1 year
          maxEntries: 10, //Cache up to 10 CSS files
        }),
        new workbox.cacheableResponse.CacheableResponsePlugin({
          statuses: [0, 200], // Caching successful responses
        }),
      ],
    })
  );

  // Caching CDN’s JS resources
  workbox.routing.registerRoute(
    ({ url }) => CDN_JS.includes(url.href),
    new workbox.strategies.CacheFirst({
      cacheName: 'cdn-scripts',
      plugins: [
        new workbox.expiration.ExpirationPlugin({
          maxAgeSeconds: 365 * 24 * 60 * 60, // Increase cache to 1 year
          maxEntries: 20, // Cache up to 20 JS files
        }),
        new workbox.cacheableResponse.CacheableResponsePlugin({
          statuses: [0, 200], //Caching successful responses
        }),
      ],
    })
  );
}

//Caching local static resources regardless of whether CDN mode is enabled
workbox.routing.registerRoute(
  /\.(?:js|css|png|jpg|jpeg|svg|gif|ico|woff|woff2|eot|ttf|otf)$/,
  new workbox.strategies.StaleWhileRevalidate({
    cacheName: 'static-resources',
    plugins: [
      new workbox.expiration.ExpirationPlugin({
        maxAgeSeconds: 7 * 24 * 60 * 60, //7 days cache
        maxEntries: 50, // Cache up to 50 files
      }),
    ],
  })
);

// Caching HTML pages
workbox.routing.registerRoute(
  /\.html$/,
  new workbox.strategies.NetworkFirst({
    cacheName: 'html-cache',
    plugins: [
      new workbox.expiration.ExpirationPlugin({
        maxAgeSeconds: 1 * 24 * 60 * 60, // 1 day cache
        maxEntries: 10,//Cache up to 10 HTML files
      }),
    ],
  })
);

// Offline pages - use more reliable processing
workbox.routing.setCatchHandler(async ({ event }) => {
  // Returns the appropriate default page based on the request type
  switch (event.request.destination) {
    case 'document':
      //If it is a web page request, return to the offline page
      return caches.match(OFFLINE_URL);
    default:
      // All other requests return an error
      return Response.error();
  }
}); 