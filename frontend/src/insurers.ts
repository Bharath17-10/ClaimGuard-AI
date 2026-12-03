import type { InsuranceType } from "./api";

export type InsurerListing = {
  name: string;
  plansUrl: string;
  contactUrl: string;
  portalUrl: string;
};

export const insurerDirectory: Partial<
  Record<InsuranceType, readonly InsurerListing[]>
> = {
  health: [
    {
      name: "HDFC ERGO General Insurance",
      plansUrl: "https://www.hdfcergo.com/health-insurance",
      contactUrl: "https://www.hdfcergo.com/customer-voice/customer-care",
      portalUrl: "https://selfhelp.hdfcergo.com/",
    },
    {
      name: "Tata AIG General Insurance",
      plansUrl: "https://www.tataaig.com/health-insurance",
      contactUrl: "https://www.tataaig.com/contact-us",
      portalUrl: "https://www.tataaig.com/customer-service",
    },
    {
      name: "Star Health & Allied Insurance",
      plansUrl: "https://www.starhealth.in/health-insurance/",
      contactUrl: "https://www.starhealth.in/contact/",
      portalUrl: "https://www.starhealth.in/customer-portal/",
    },
  ],
  bike: [
    {
      name: "HDFC ERGO General Insurance",
      plansUrl: "https://www.hdfcergo.com/two-wheeler-insurance",
      contactUrl: "https://www.hdfcergo.com/customer-voice/customer-care",
      portalUrl: "https://selfhelp.hdfcergo.com/",
    },
    {
      name: "Tata AIG General Insurance",
      plansUrl: "https://www.tataaig.com/motor-insurance/two-wheeler-insurance",
      contactUrl: "https://www.tataaig.com/contact-us",
      portalUrl: "https://www.tataaig.com/customer-service",
    },
  ],
  car: [
    {
      name: "HDFC ERGO General Insurance",
      plansUrl: "https://www.hdfcergo.com/car-insurance",
      contactUrl: "https://www.hdfcergo.com/customer-voice/customer-care",
      portalUrl: "https://selfhelp.hdfcergo.com/",
    },
    {
      name: "Tata AIG General Insurance",
      plansUrl: "https://www.tataaig.com/motor-insurance/car-insurance",
      contactUrl: "https://www.tataaig.com/contact-us",
      portalUrl: "https://www.tataaig.com/customer-service",
    },
  ],
  home: [
    {
      name: "HDFC ERGO General Insurance",
      plansUrl: "https://www.hdfcergo.com/home-insurance",
      contactUrl: "https://www.hdfcergo.com/customer-voice/customer-care",
      portalUrl: "https://selfhelp.hdfcergo.com/",
    },
    {
      name: "Tata AIG General Insurance",
      plansUrl: "https://www.tataaig.com/home-insurance",
      contactUrl: "https://www.tataaig.com/contact-us",
      portalUrl: "https://www.tataaig.com/customer-service",
    },
  ],
  life: [
    {
      name: "HDFC Life Insurance",
      plansUrl: "https://www.hdfclife.com/term-insurance-plans",
      contactUrl: "https://www.hdfclife.com/customer-service/contact-us",
      portalUrl: "https://myaccount.hdfclife.com/",
    },
    {
      name: "Life Insurance Corporation of India",
      plansUrl: "https://licindia.in/",
      contactUrl: "https://licindia.in/web/guest/contact-us",
      portalUrl: "https://licindia.in/web/guest/customer-portal",
    },
  ],
  travel: [
    {
      name: "HDFC ERGO General Insurance",
      plansUrl: "https://www.hdfcergo.com/travel-insurance",
      contactUrl: "https://www.hdfcergo.com/customer-voice/customer-care",
      portalUrl: "https://selfhelp.hdfcergo.com/",
    },
    {
      name: "Tata AIG General Insurance",
      plansUrl: "https://www.tataaig.com/travel-insurance",
      contactUrl: "https://www.tataaig.com/contact-us",
      portalUrl: "https://www.tataaig.com/customer-service",
    },
  ],
  shop: [
    {
      name: "Tata AIG General Insurance",
      plansUrl: "https://www.tataaig.com/sme-insurance",
      contactUrl: "https://www.tataaig.com/contact-us",
      portalUrl: "https://www.tataaig.com/customer-service",
    },
  ],
  family: [
    {
      name: "HDFC ERGO General Insurance",
      plansUrl: "https://www.hdfcergo.com/health-insurance",
      contactUrl: "https://www.hdfcergo.com/customer-voice/customer-care",
      portalUrl: "https://selfhelp.hdfcergo.com/",
    },
    {
      name: "Tata AIG General Insurance",
      plansUrl: "https://www.tataaig.com/health-insurance",
      contactUrl: "https://www.tataaig.com/contact-us",
      portalUrl: "https://www.tataaig.com/customer-service",
    },
    {
      name: "Star Health & Allied Insurance",
      plansUrl: "https://www.starhealth.in/health-insurance/",
      contactUrl: "https://www.starhealth.in/contact/",
      portalUrl: "https://www.starhealth.in/customer-portal/",
    },
  ],
};
