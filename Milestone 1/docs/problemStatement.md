# AI-Powered Restaurant Recommendation System (Zomato Use Case)

## Context

You are tasked with building an AI-powered restaurant recommendation service inspired by Zomato.

This is the project context for NextLeap Applied Generative AI Bootcamp, Milestone 1.

## Objective

Design and implement an application that:

- Takes user preferences (such as location, budget, cuisine, and ratings)
- Uses a real-world dataset of restaurants
- Leverages an LLM to generate personalized, human-like recommendations
- Displays clear and useful results to the user

## System workflow

### 1. Data ingestion

- Load and preprocess the Zomato dataset from Hugging Face: [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation)
- Extract relevant fields such as restaurant name, location, cuisine, cost, rating, and related attributes

### 2. User input

Collect user preferences:

- Location (for example, Delhi, Bangalore)
- Budget (low, medium, high)
- Cuisine (for example, Italian, Chinese)
- Minimum rating
- Any additional preferences (for example, family-friendly, quick service)

### 3. Integration layer

- Filter and prepare relevant restaurant data based on user input
- Pass structured results into an LLM prompt
- Design a prompt that helps the LLM reason and rank options

### 4. Recommendation engine

Use the LLM to:

- Rank restaurants
- Provide explanations (why each recommendation fits)
- Optionally summarize choices

### 5. Output display

Present the top recommendations in a user-friendly format:

- Restaurant name
- Cuisine
- Rating
- Estimated cost
- AI-generated explanation

## End-to-end flow

1. Ingest and preprocess the Zomato restaurant dataset.
2. Collect the user's location, budget, cuisine, minimum rating, and any extra preferences.
3. Filter the dataset to restaurants that match those constraints.
4. Pass the filtered, structured results to an LLM with a prompt that asks it to reason and rank.
5. Return the top recommendations, each with a name, cuisine, rating, estimated cost, and a short explanation of why it fits.
