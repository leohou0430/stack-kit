/* eslint-disable */
/* tslint:disable */
// @ts-nocheck
/*
 * ---------------------------------------------------------------
 * ## THIS FILE WAS GENERATED VIA SWAGGER-TYPESCRIPT-API        ##
 * ##                                                           ##
 * ## AUTHOR: acacode                                           ##
 * ## SOURCE: https://github.com/acacode/swagger-typescript-api ##
 * ---------------------------------------------------------------
 */

export interface Exhibit {
  id: string;
  title: string;
}

export interface ExhibitList {
  items: Exhibit[];
}

export interface ProblemDetail {
  type?: string;
  title: string;
  status: number;
  detail?: string;
}
